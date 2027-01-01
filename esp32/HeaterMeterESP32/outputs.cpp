// Blower supply, servo and watchdog heartbeat for the HeaterMeter ESP32 board.
// The numbered rules are in ../hardware/README.md, "What the firmware must do".
#include <Arduino.h>
#include <driver/gpio.h>
#include "grillpid.h"
#include "hal_esp32.h"
#include "outputs.h"
#include "safety.h"

extern GrillPid pid;

// Blower voltage. The converter regulates itself to within 4%, so there is no software loop:
// one that trusted the voltage at the RJ45 would push harder into a shorted cable.
#define VOLTS_LOWEST  4.8f   // with the PWM pin high
#define VOLTS_PWM_LOW 11.43f // with the PWM pin low
#define VOLTS_MAX     11.2f  // rule 3
#define VOLTS_0PCT    5.0f   // the v4.3's range starts here too
#define VOLTS_EASY    8.0f   // while the servo moves a heavy load's worth, or current is unknown
#define PWM_HZ        25000  // rule 13
#define PWM_BITS      10
#define RAMP_MS       500    // lowest to highest voltage
#define BOOST_MS      200    // then hold it, to get any blower turning. The v4.3 does this too
#define STOP_WAIT_MS  200    // at the lowest voltage already
#define TRIP_WAIT_MS  2000   // the converter's output has to fall from wherever it was
#define RETRIES       3
#define GOOD_MS       60000  // running this long without trouble forgets earlier trips

// Currents in amps, measured where the cable returns to the board
#define AMPS_OVERLOAD 1.55f  // rule 4: the fuse limits at 1.6 to 1.9A
#define AMPS_SERVO    1.4f   // rule 9
#define AMPS_AVERAGE  1.2f   // rule 10
#define AMPS_BUSY     0.8f   // rule 7: above this, the blower slows before the servo moves
#define AMPS_NOTHING  0.020f // less than any blower at 8V or more, and more than a servo at rest varies

#define RAIL_GOOD     13.5f
#define RAIL_LOW      13.0f  // rule 6
#define RAIL_DEAD     11.5f
#define CABLE_VOLTS   2.0f   // rule 8

#define BEAT_LATE_MS  150    // the watchdog may have let go from 200ms on
#define SERVO_BITS    14     // 1.2us steps

enum BlowerState { BLOWER_OFF, BLOWER_RAMP, BLOWER_BOOST, BLOWER_RUN, BLOWER_STOP };

static BlowerState blower;
static unsigned char requested;
static float setVolts = VOLTS_LOWEST;
static float ceiling = VOLTS_MAX;    // lowered by the supply and current limits
static unsigned long blowerSince;    // when the state began
static unsigned int blowerWait;      // how long to stay off
static unsigned char blowerTrips;
static bool blowerLocked;
static bool chargerLocked;
static unsigned long blowerGood;
static volatile bool blowerFault;

static bool servoOn;
static unsigned int servoTicks;      // pulse length in 0.5us, 0 is no pulse
static unsigned long servoSince, servoStep, servoMoved;
static unsigned int servoWait;
static unsigned char servoTrips;
static bool servoLocked;
static bool servoOverloaded;
static bool servoNeedsRoom;          // it has somewhere to go, but the blower has to slow first
static unsigned long servoGood;
static volatile bool servoFault;

static float blowerVolts, railVolts, amps, averageAmps, idleAmps;
static bool ampsKnown;
static bool railBad = true, cableFault, sensorLost;
static unsigned long now, lastRun, lastBeat;

static volatile unsigned long tachPulses;
static unsigned int tachHz;
static bool hasTach, noBlower, noBlowerSeen, stalled;

// True once a condition has lasted for ms of calls. Time without it counts only if it's reset.
struct Timer
{
  unsigned long ms;
  bool lasted(bool condition, unsigned long elapsed, unsigned long limit)
  {
    ms = condition ? min(ms + elapsed, 1000000UL) : 0;
    return condition && ms >= limit;
  }
};

// The fuses clear a fault between their own retries, about every 0.1 seconds (rule 4)
static void ARDUINO_ISR_ATTR blowerFaultIsr(void)
{
  digitalWrite(PIN_BLOWER_EN, LOW);
  blowerFault = true;
}

static void ARDUINO_ISR_ATTR servoFaultIsr(void)
{
  digitalWrite(PIN_SERVO_EN, LOW);
  servoFault = true;
}

static void ARDUINO_ISR_ATTR tachIsr(void)
{
  tachPulses = tachPulses + 1;
}

static void writeVolts(float volts)
{
  setVolts = constrain(volts, VOLTS_LOWEST, VOLTS_MAX);
  const float duty = (VOLTS_PWM_LOW - setVolts) / (VOLTS_PWM_LOW - VOLTS_LOWEST);
  ledcWrite(PIN_BLOWER_VOLTS, lround(duty * (1 << PWM_BITS)));
}

static void setBlower(BlowerState state)
{
  blower = state;
  blowerSince = now;
}

static void blowerOff(unsigned int wait)
{
  digitalWrite(PIN_BLOWER_EN, LOW);
  writeVolts(VOLTS_LOWEST);
  setBlower(BLOWER_OFF);
  blowerWait = wait;
}

static bool blowerIsOn(void)
{
  return blower != BLOWER_OFF;
}

static void blowerTrip(bool *locked)
{
  blowerOff(TRIP_WAIT_MS);
  blowerGood = 0;
  if (++blowerTrips > RETRIES)
    *locked = true;
}

static void servoWrite(unsigned int ticks)
{
  if (ticks == servoTicks)
    return;
  servoTicks = ticks;
  ledcWrite(PIN_SERVO, ((unsigned long)ticks << SERVO_BITS) / (2UL * SERVO_REFRESH));
}

static void servoOff(unsigned int wait)
{
  digitalWrite(PIN_SERVO_EN, LOW);
  servoWrite(0);
  if (servoOn || wait > servoWait)
    servoSince = now;
  servoOn = false;
  servoWait = wait;
}

static void servoTrip(void)
{
  servoOff(TRIP_WAIT_MS);
  servoGood = 0;
  if (++servoTrips > RETRIES)
    servoLocked = true;
}

void outputsShutdown(void)
{
  blowerOff(TRIP_WAIT_MS);
  servoOff(TRIP_WAIT_MS);
}

void outputsSetup(void)
{
  // Resistors hold these low after a power-up. A crash can leave them high, and digitalWrite()
  // does nothing before pinMode(), so set the level directly first
  for (uint8_t pin : { PIN_BLOWER_EN, PIN_SERVO_EN, PIN_HEARTBEAT, PIN_FAN_PWM })
  {
    gpio_set_level((gpio_num_t)pin, 0);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }
  ledcAttach(PIN_BLOWER_VOLTS, PWM_HZ, PWM_BITS);
  ledcAttach(PIN_SERVO, 1000000 / SERVO_REFRESH, SERVO_BITS);
  ledcWrite(PIN_SERVO, 0);
  pinMode(PIN_BLOWER_FAULT, INPUT); // these three have resistors on the board
  pinMode(PIN_SERVO_FAULT, INPUT);
  pinMode(PIN_TACH, INPUT);
  attachInterrupt(PIN_BLOWER_FAULT, blowerFaultIsr, FALLING);
  attachInterrupt(PIN_SERVO_FAULT, servoFaultIsr, FALLING);
  attachInterrupt(PIN_TACH, tachIsr, FALLING);
  now = lastRun = millis();
  outputsShutdown();
}

void blowerRequest(unsigned char percent)
{
  requested = min(percent, (unsigned char)100);
}

// Rule 1. Each beat is sent by this loop after a complete pass. After a gap the watchdog may
// already have cut the power, and the next beat would restore it at the old voltage.
static void heartbeat(void)
{
  static bool level;
  if (now - lastBeat > BEAT_LATE_MS && (blowerIsOn() || servoOn))
    outputsShutdown();
  lastBeat = now;
  level = !level;
  digitalWrite(PIN_HEARTBEAT, level);
}

static float readVolts(uint8_t pin, float divider)
{
  unsigned long sum = 0;
  for (uint8_t i = 0; i < 4; ++i)
    sum += analogReadMilliVolts(pin);
  return sum * divider / 4000.0f;
}

static void measure(unsigned int elapsed)
{
  blowerVolts += (readVolts(PIN_BLOWER_SENSE, 4.9f) - blowerVolts) * 0.3f;
  railVolts += (readVolts(PIN_RAIL_SENSE, 7.2f) - railVolts) * 0.3f;

  float value;
  if (cableCurrent(&value))
  {
    amps = value;
    ampsKnown = true;
    averageAmps += (amps - averageAmps) * (elapsed / 10000.0f);
  }
  else
    ampsKnown = false;

  // What the servo draws by itself, to tell whether the blower adds anything
  if (ampsKnown && !blowerIsOn() && now - blowerSince > 1000 && now - servoMoved > 1000)
    idleAmps += (amps - idleAmps) * (elapsed / 500.0f);

  static unsigned long tachStart, tachBefore;
  if (now - tachStart >= 1000)
  {
    const unsigned long pulses = tachPulses;
    tachHz = (pulses - tachBefore) * 1000UL / (now - tachStart);
    tachBefore = pulses;
    tachStart = now;
  }
}

static void checkSupply(unsigned int elapsed)
{
  static Timer good, low, dead;
  if (railBad)
  {
    if (good.lasted(railVolts > RAIL_GOOD, elapsed, 1000))
      railBad = false;
    return;
  }
  // Slowing the blower comes first, in limitBlower()
  const bool tooLow = low.lasted(railVolts < RAIL_LOW && ceiling <= VOLTS_LOWEST, elapsed, 1000);
  if (dead.lasted(railVolts < RAIL_DEAD, elapsed, 20) || tooLow)
  {
    railBad = true;
    low.ms = dead.ms = good.ms = 0;
    if (blowerIsOn())
      blowerTrip(&chargerLocked);
  }
}

// Rule 8: with the blower off, nothing may put voltage on its wire
static void checkCable(unsigned int elapsed)
{
  static Timer present, absent;
  const bool settled = !blowerIsOn() && now - blowerSince > 3000; // a blower still turning makes some
  if (cableFault)
    cableFault = !absent.lasted(blowerVolts < CABLE_VOLTS * 0.75f, elapsed, 1000);
  if (!present.lasted(settled && blowerVolts > CABLE_VOLTS, elapsed, 200))
    return;
  present.ms = 0;
  if (servoOn)
    servoTrip(); // probably shorted to the servo's supply. Trying again shows if it's still there
  else if (now - servoSince > 500)
    cableFault = true; // it comes from outside
}

static void checkOverload(unsigned int elapsed)
{
  static Timer high, pulledDown;
  if (blowerFault)
  {
    blowerFault = false;
    if (blowerIsOn())
      blowerTrip(&blowerLocked);
  }
  if (servoFault)
  {
    servoFault = false;
    if (servoOn)
      servoTrip();
  }

  // Starting takes more current, for a moment (rule 10)
  const bool starting = blower == BLOWER_RAMP || blower == BLOWER_BOOST;
  const bool overCurrent = high.lasted(blowerIsOn() && ampsKnown && amps > AMPS_OVERLOAD, elapsed,
    starting ? 1000 : 200);
  const bool tooLow = pulledDown.lasted(blowerIsOn() && now - blowerSince > 50
    && blowerVolts < setVolts - 2.0f, elapsed, 200);
  if (tooLow || overCurrent)
  {
    high.ms = pulledDown.ms = 0;
    blowerTrip(&blowerLocked);
  }
}

// Rules 6, 9 and 10. Lowers the highest allowed voltage quickly and raises it slowly.
static void limitBlower(unsigned int elapsed)
{
  static Timer stillHigh;
  const bool starting = blower == BLOWER_RAMP || blower == BLOWER_BOOST;
  float voltsPerSecond = averageAmps < AMPS_AVERAGE - 0.1f && railVolts > RAIL_LOW + 0.3f ? 0.1f : 0;
  if (averageAmps > AMPS_AVERAGE)
    voltsPerSecond = -0.3f;
  if (stillHigh.lasted(!starting && !servoOn && ampsKnown && amps > AMPS_SERVO, elapsed, 300))
    voltsPerSecond = -5.0f;
  if (railVolts < RAIL_LOW)
    voltsPerSecond = -10.0f;
  ceiling = constrain(ceiling + voltsPerSecond * elapsed / 1000.0f, VOLTS_LOWEST, VOLTS_MAX);
}

static bool servoIsMoving(void)
{
  return servoOn && now - servoMoved < 300;
}

// The blower takes too much power for the servo to move as well (rule 7)
static bool blowerIsHeavy(void)
{
  return blower == BLOWER_RAMP || blower == BLOWER_BOOST
    || (blowerIsOn() && setVolts > VOLTS_EASY && (!ampsKnown || amps - idleAmps > AMPS_BUSY));
}

static void blowerDoWork(unsigned int elapsed)
{
  // The request is only worth following while the temperature control keeps running
  const bool stopNow = safetyBlocksOutput() || cableFault || railBad
    || now - pid.getLastWorkMillis() > 3000;
  const bool wanted = requested != 0 && !stopNow && !blowerLocked && !chargerLocked;

  if (blowerIsOn())
  {
    if (stopNow)
    {
      blowerOff(TRIP_WAIT_MS);
      return;
    }
    blowerGood += elapsed;
    if (blowerGood >= GOOD_MS)
      blowerTrips = 0;
  }

  // After a trip, take longer to start
  const float step = (VOLTS_MAX - VOLTS_LOWEST) * elapsed / (RAMP_MS * (1 + blowerTrips));

  switch (blower)
  {
    case BLOWER_OFF:
      if (wanted && now - blowerSince >= blowerWait && !servoIsMoving()
        && blowerVolts < CABLE_VOLTS && digitalRead(PIN_BLOWER_FAULT) == HIGH)
      {
        writeVolts(VOLTS_LOWEST); // rule 2
        blowerFault = false;
        setBlower(BLOWER_RAMP);
        digitalWrite(PIN_BLOWER_EN, HIGH);
      }
      break;

    case BLOWER_RAMP:
      writeVolts(min(setVolts + step, ceiling));
      if (setVolts >= ceiling - 0.01f)
        setBlower(BLOWER_BOOST);
      break;

    case BLOWER_BOOST:
      if (now - blowerSince >= BOOST_MS)
        setBlower(BLOWER_RUN);
      break;

    case BLOWER_RUN:
    {
      if (!wanted)
      {
        setBlower(BLOWER_STOP);
        break;
      }
      float target = min(VOLTS_0PCT + (VOLTS_MAX - VOLTS_0PCT) * requested / 100, ceiling);
      if (!ampsKnown || ((servoNeedsRoom || servoIsMoving()) && amps - idleAmps > AMPS_BUSY))
        target = min(target, VOLTS_EASY);
      writeVolts(constrain(target, setVolts - step, setVolts + step));
      break;
    }

    case BLOWER_STOP:
      // Down to the lowest voltage first, so the next start begins there
      writeVolts(setVolts - (VOLTS_MAX - VOLTS_LOWEST) * elapsed / 200);
      if (setVolts <= VOLTS_LOWEST)
        blowerOff(STOP_WAIT_MS);
      break;
  }
}

// An unplugged or stuck blower only causes a warning: the damper and the alarms still work
static void checkTurning(unsigned int elapsed)
{
  static unsigned long nothingFor, turnFor;
  static unsigned int turnPulses;
  static unsigned long pulsesBefore;
  const unsigned long pulses = tachPulses;
  const unsigned int newPulses = pulses - pulsesBefore;
  pulsesBefore = pulses;
  if (!blowerIsOn())
    return;

  // Ten pulses within 5 seconds of running, added up across the 10-second cycles of a slow
  // blower. A blocked one that keeps trying gives a pulse now and then.
  // Only blowers that have sent a speed signal are expected to
  turnPulses += newPulses;
  turnFor += elapsed;
  if (turnPulses >= 10)
  {
    hasTach = true;
    stalled = false;
    turnPulses = turnFor = 0;
  }
  else if (turnFor >= 5000)
  {
    stalled = hasTach;
    turnPulses = turnFor = 0;
  }

  const bool boost = blower == BLOWER_BOOST && now - blowerSince > 100;
  if (!boost && blower != BLOWER_RUN)
    return;

  // At a low voltage a small blower draws too little to tell it from the servo. Every start
  // passes through the highest voltage, so count that tenfold to notice within a few starts
  if (ampsKnown && !servoIsMoving() && setVolts >= VOLTS_EASY)
  {
    if (amps - idleAmps < AMPS_NOTHING)
      nothingFor += boost ? 10 * elapsed : elapsed;
    else if (amps - idleAmps > 1.25f * AMPS_NOTHING)
    {
      nothingFor = 0;
      noBlower = noBlowerSeen = false;
    }
    if (nothingFor >= 5000 && !noBlowerSeen)
      noBlower = true;
  }
}

static void servoDoWork(unsigned int elapsed)
{
  static Timer high, known;
  const bool starting = blower == BLOWER_RAMP || blower == BLOWER_BOOST;

  // Rule 9. A servo only counts as the cause if the current falls without it
  if (servoOverloaded && now - servoSince > 300 && ampsKnown)
  {
    servoOverloaded = false;
    if (amps > AMPS_SERVO && servoTrips > 0 && !servoLocked)
      --servoTrips;
  }
  const bool tooHigh = high.lasted(servoOn && ampsKnown && amps > AMPS_SERVO, elapsed, starting ? 900 : 300);
  const bool readingsBack = known.lasted(ampsKnown, elapsed, 1000);
  if (tooHigh)
  {
    high.ms = 0;
    servoTrip();
    servoOverloaded = true;
  }
  if (servoOn && !ampsKnown) // the last reading is already 200ms old
    servoOff(TRIP_WAIT_MS);
  sensorLost = !readingsBack;

  if (servoOn)
  {
    servoGood += elapsed;
    if (servoGood >= GOOD_MS)
      servoTrips = 0;
  }

  if (now - servoStep < SERVO_REFRESH / 1000)
    return;
  servoStep = now;

  servoNeedsRoom = false;

  if (!servoOn)
  {
    if (servoLocked || cableFault || !readingsBack || now - servoSince < servoWait
      || digitalRead(PIN_SERVO_FAULT) == LOW)
      return;
    const unsigned int first = pid.getServoStepNext(0);
    if (first == 0) // turned off by the user
      return;
    servoNeedsRoom = blowerIsHeavy();
    if (servoNeedsRoom)
      return;
    servoFault = false;
    servoOn = true;
    servoSince = servoMoved = now;
    servoWrite(first); // the right pulses before the power
    digitalWrite(PIN_SERVO_EN, HIGH);
    return;
  }

  servoNeedsRoom = (int)servoTicks != pid.getServoTarget() && blowerIsHeavy();
  if (servoNeedsRoom)
    return;
  const unsigned int next = pid.getServoStepNext(servoTicks);
  if (next == 0)
    servoOff(STOP_WAIT_MS); // turned off by the user, and the damper has had time to close
  else if (next != servoTicks)
  {
    servoMoved = now;
    servoWrite(next);
  }
}

void outputsDoWork(void)
{
  now = millis();
  const unsigned int elapsed = min(now - lastRun, 100UL);
  lastRun = now;
  heartbeat();
  measure(elapsed);
  checkOverload(elapsed);
  checkSupply(elapsed);
  checkCable(elapsed);
  limitBlower(elapsed);
  blowerDoWork(elapsed);
  checkTurning(elapsed);
  servoDoWork(elapsed);
}

unsigned char outputsFaults(void)
{
  return (blowerLocked ? OUTFAULT_BLOWER : 0)
    | (servoLocked ? OUTFAULT_SERVO : 0)
    | (cableFault ? OUTFAULT_CABLE : 0)
    | (chargerLocked || railBad ? OUTFAULT_CHARGER : 0)
    | (noBlower ? OUTFAULT_NO_BLOWER : 0)
    | (stalled ? OUTFAULT_STALLED : 0)
    | (sensorLost ? OUTFAULT_SENSOR : 0);
}

void outputsRestart(void)
{
  if (blowerLocked || chargerLocked)
    blowerTrips = 0;
  blowerLocked = chargerLocked = false;
  if (servoLocked)
    servoTrips = 0;
  servoLocked = false;
  // Someone who uses only a damper sees this once. It comes back after a blower has been seen
  noBlowerSeen = noBlowerSeen || noBlower;
  noBlower = false;
  // A different blower may have no speed signal
  if (stalled)
    hasTach = stalled = false;
}

float outputsBlowerVolts(void) { return blowerVolts; }
float outputsRailVolts(void) { return railVolts; }
float outputsSetVolts(void) { return blowerIsOn() ? setVolts : 0; }
float outputsAmps(void) { return ampsKnown ? amps : 0; }
unsigned int outputsBlowerRpm(void) { return tachHz * 30; } // two pulses per turn
