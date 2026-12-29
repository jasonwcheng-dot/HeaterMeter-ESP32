// HeaterMeter Copyright 2019 Bryan Mayland <bmayland@capnbry.net>
// ESP32 port: the AVR timer and ADC interrupts are gone. Probe readings come from
// adc_ads1115.cpp. Blower and servo positions are calculated but not driven yet.
#include <math.h>
#include <string.h>

#include "hmstrings.h"
#include "grillpid.h"
#include "ad8495_lin.h"

#define bit_is_set(value, b) ((value) & (1 << (b))) // from avr-libc

extern GrillPid pid;

// Servo ticks stay 0.5us, the same as TIMER1 on the 16MHz AVR
#define uSecToTicks(x) (2U * (x))

// LERP percentage o into the range [A,B]. B - A must be < 327
#define mappct(o, a, b)  ((((int)b - (int)a) * (int)o / 100) + (int)a)

#define DIFFMAX(x,y,d) ((x - y + d) <= (d*2U))

// Every blower write goes through here. This version has no blower output:
// the value is only shown on the screen and serial port.
static void blowerWrite(unsigned char value)
{
  (void)value;
}

static void calcExpMovingAverage(const float smooth, float *currAverage, float newValue)
{
  newValue = newValue - *currAverage;
  *currAverage = *currAverage + (smooth * newValue);
}

void ProbeAlarm::updateStatus(int value)
{
  // Low: Arming point >= Thresh + 1.0f, Trigger point < Thresh
  // A low alarm set for 100 enables at 101.0 and goes off at 99.9999...
  if (getLowEnabled())
  {
    if (value >= (getLow() + 1))
      Armed[ALARM_IDX_LOW] = true;
    else if (value < getLow() && Armed[ALARM_IDX_LOW])
      Ringing[ALARM_IDX_LOW] = true;
  }

  // High: Arming point < Thresh - 1.0f, Trigger point >= Thresh
  // A high alarm set for 100 enables at 98.9999... and goes off at 100.0
  if (getHighEnabled())
  {
    if (value < (getHigh() - 1))
      Armed[ALARM_IDX_HIGH] = true;
    else if (value >= getHigh() && Armed[ALARM_IDX_HIGH])
      Ringing[ALARM_IDX_HIGH] = true;
  }

  if (pid.isLidOpen())
    Ringing[ALARM_IDX_LOW] = Ringing[ALARM_IDX_HIGH] = false;
}

void ProbeAlarm::setHigh(int value)
{
  setThreshold(ALARM_IDX_HIGH, value);
}

void ProbeAlarm::setLow(int value)
{
  setThreshold(ALARM_IDX_LOW, value);
}

void ProbeAlarm::setThreshold(unsigned char idx, int value)
{
  Armed[idx] = false;
  Ringing[idx] = false;
  /* 0 just means silence */
  if (value == 0)
    return;
  Thresholds[idx] = value;
}

TempProbe::TempProbe(const unsigned char pin) :
  _pin(pin), _tempStatus(TSTATUS_NONE)
{
}

void TempProbe::loadConfig(struct __eeprom_probe *config)
{
  _probeType = config->probeType;
  Offset = config->tempOffset;
  memcpy(Steinhart, config->steinhart, sizeof(Steinhart));
  Alarms.setLow(config->alarmLow);
  Alarms.setHigh(config->alarmHigh);
}

void TempProbe::setProbeType(unsigned char probeType)
{
  _probeType = probeType;
  _tempStatus = TSTATUS_NONE;
  resetTemperatureAvg();
}

void TempProbe::calcTemp(unsigned int adcval)
{
  const unsigned char powBits = pow(2, TEMP_OVERSAMPLE_BITS);
  const float ADCmax = 1023U * powBits;

  // Units 'A' = ADC value
  if (pid.getUnits() == 'A')
  {
    Temperature = adcval;
    _tempStatus = TSTATUS_OK;
    return;
  }

  if (_probeType == PROBETYPE_TC_ANALOG)
  {
    float mvScale = Steinhart[3];
    // Commented out because there's no "divide by zero" exception so
    // just allow undefined results to save prog space
    //if (mvScale == 0.0f)
    //  mvScale = 1.0f;
    // If scale is <100 it is assumed to be mV/C with a 3.3V reference
    if (mvScale < 100.0f)
      mvScale = 3300.0f / mvScale;
#if defined(GRILLPID_DYNAMIC_RANGE)
    if (analogIsBandgapReference(_pin))
    {
      analogSetBandgapReference(_pin, adcval < (1000U * powBits));
      mvScale /= 1023.0f / adcState.bandgapAdc;
      // If ADC is within ADCRange of MAX, this is usually an unplug of the probe.
      // Range is in 8 bit units, so it needs *4 to be brought back to 10bit
      if (adcval + (4U * powBits * (unsigned int)analogReadRange(_pin)) > (1022U * powBits))
      {
        _tempStatus = TSTATUS_NONE;
        return;
      }
    }
    else
      analogSetBandgapReference(_pin, adcval < (300U * powBits));
#endif
    setTemperatureC(
      tcNonlinearCompensate(adcval / ADCmax * mvScale)
    );
    return;
  }

  // Ignore probes within 1 LSB of max. TC don't need this as their min/max
  // values are rejected as outside limits in setTemperatureC()
  if (adcval > (1022U * powBits) || adcval == 0)
  {
    _tempStatus = TSTATUS_NONE;
    return;
  }

  /* if PROBETYPE_INTERNAL */
  float R, T;
  R = Steinhart[3] / ((ADCmax / (float)adcval) - 1.0f);

  // Units 'R' = resistance, unless this is the pit probe (which should spit out Celsius)
  if (pid.getUnits() == 'R' && this != pid.Probes[TEMP_CTRL])
  {
    Temperature = R;
    _tempStatus = TSTATUS_OK;
    return;
  };

  // Compute degrees K
  R = log(R);
  T = 1.0f / ((Steinhart[2] * R * R + Steinhart[1]) * R + Steinhart[0]);

  setTemperatureC(T - 273.15f);
}

void TempProbe::processPeriod(void)
{
  // Called once per measurement period after temperature has been calculated
  if (hasTemperature())
  {
    if (!_hasTempAvg)
    {
      TemperatureAvg = Temperature;
      _hasTempAvg = true;
    }
    else
      calcExpMovingAverage(TEMPPROBE_AVG_SMOOTH, &TemperatureAvg, Temperature);

    if (!pid.isDisabled())
    {
      Alarms.updateStatus(Temperature);
      return;
    }
  }

  // !hasTemperature() || pid.getDisabled()
  Alarms.silenceAll();
}

void TempProbe::setTemperatureC(float T)
{
  // Apply offset
  float offsetC = Offset;
  if (pid.getUnits() == 'F')
    offsetC = offsetC * (5.0f / 9.0f);
  T += offsetC;

  // Sanity - anything less than -100C (-148F) or greater than 500C (932F) is rejected
  if (!(T > -100.0f)) // also catches a result that is not a number
    _tempStatus = TSTATUS_LOW;
  else if (T >= 500.0f)
    _tempStatus = TSTATUS_HIGH;
  else
  {
    if (pid.getUnits() == 'F')
      Temperature = (T * (9.0f / 5.0f)) + 32.0f;
    else
      Temperature = T;
    _tempStatus = TSTATUS_OK;
  }
}

void TempProbe::status(void) const
{
  if (hasTemperature())
    SerialX.print(Temperature, 1);
  else
    Serial_char('U');
  Serial_csv();
}

void GrillPid::init(void)
{
  updateControlProbe();
}

void __attribute__ ((noinline)) GrillPid::updateControlProbe(void)
{
  // Set control to the first non-Disabled probe. If all probes are disabled, return TEMP_PIT
  Probes[TEMP_CTRL] = Probes[TEMP_PIT];
  for (uint8_t i=0; i<TEMP_COUNT; ++i)
    if (Probes[i]->getProbeType() != PROBETYPE_DISABLED)
    {
      Probes[TEMP_CTRL] = Probes[i];
      break;
    }
}

void GrillPid::setProbeType(unsigned char idx, unsigned char probeType)
{
  Probes[idx]->setProbeType(probeType);
  updateControlProbe();
}

void GrillPid::setOutputFlags(unsigned char value)
{
  _outputFlags = value;
}

void GrillPid::servoRangeChanged(void)
{
#if defined(SERVO_MIN_THRESH)
  _servoHoldoff = SERVO_MAX_HOLDOFF;
#endif
}

void GrillPid::setServoMinPos(unsigned char value)
{
  _servoMinPos = value;
  servoRangeChanged();
}

void GrillPid::setServoMaxPos(unsigned char value)
{
  _servoMaxPos = value;
  servoRangeChanged();
}

unsigned int GrillPid::countOfType(unsigned char probeType) const
{
  unsigned char retVal = 0;
  for (unsigned char i=0; i<TEMP_COUNT; ++i)
    if (Probes[i]->getProbeType() == probeType)
      ++retVal;
  return retVal;  
}

/* Calucluate the desired output percentage using the proportional-integral-derivative (PID) controller algorithm */
inline void GrillPid::calcPidOutput(void)
{
  unsigned char lastOutput = _pidOutput;
  _pidOutput = 0;

  // If the pit probe is registering 0 degrees, don't jack the fan up to MAX
  if (!Probes[TEMP_CTRL]->hasTemperature())
    return;

  // If we're in lid open mode, fan should be off
  if (isLidOpen())
    return;

  float currentTemp = Probes[TEMP_CTRL]->Temperature;
  float error = _setPoint - currentTemp;

  if (Pid[PIDP] < 0.0f)
    // PPPPP = fan speed percent per degree of temperature minus current
    // lambda * P * error - (1-lambda) * P * curr => P * (lambda * set - curr)
    // (Linear combination of Proportional on Measurement and Error)
    _pidCurrent[PIDP] = Pid[PIDP] * ((-GRILLPID_PONMEER_LAMBDA * _setPoint) + currentTemp);
  else
    // PPPPP = fan speed percent per degree of error (Proportional on Error)
    _pidCurrent[PIDP] = Pid[PIDP] * error;

  // IIIII = fan speed percent per degree of accumulated error
  // anti-windup: Make sure we only adjust the I term while inside the proportional control range
  unsigned char high = getPidIMax();
  if ((error < 0 && lastOutput > 0) || (error > 0 && lastOutput < high))
  {
    _pidCurrent[PIDI] += Pid[PIDI] * error;
    // If using PoMeEr, the max windup has to be extended to allow 100% output at curr == set
    float exHigh = high;
    if (Pid[PIDP] < 0.0f)
      exHigh += (-1.0f+GRILLPID_PONMEER_LAMBDA) * Pid[PIDP] * _setPoint;
    _pidCurrent[PIDI] = constrain(_pidCurrent[PIDI], 0, exHigh);
  }

  // DDDDD = fan speed percent per degree of change over TEMPPROBE_AVG_SMOOTH period (Derivative on Measurement)
  _pidCurrent[PIDD] = Pid[PIDD] * (Probes[TEMP_CTRL]->TemperatureAvg - currentTemp);
  // BBBBB = fan speed percent (always 0)
  //_pidCurrent[PIDB] = Pid[PIDB];

  float control = _pidCurrent[PIDP] + _pidCurrent[PIDI] + _pidCurrent[PIDD];
  if (!isfinite(control))
  {
    // Bad settings must never turn into full output
    _pidCurrent[PIDI] = 0;
    control = 0;
  }
  _pidOutput = constrain(control, 0.0f, 100.0f);
}

void GrillPid::adjustFeedbackVoltage(void)
{
  if (_lastBlowerOutput != 0 && bit_is_set(_outputFlags, PIDFLAG_FAN_FEEDVOLT))
  {
    // _lastBlowerOutput is the voltage we want on the feedback pin
    // adjust _feedvoltLastOutput until the ffeedback == _lastBlowerOutput
    unsigned char ffeedback = analogReadOver(APIN_FFEEDBACK, 8);
    int error = ((int)_lastBlowerOutput - (int)ffeedback);
    int newOutput = (int)_feedvoltLastOutput + (error / 2);
    _feedvoltLastOutput = constrain(newOutput, 1, 255);

#if defined(GRILLPID_FEEDVOLT_DEBUG)
    SerialX.print("HMLG,");
    SerialX.print("SMPS: ffeed="); SerialX.print(ffeedback, DEC);
    SerialX.print(" out="); SerialX.print(newOutput, DEC);
    SerialX.print(" fdesired="); SerialX.print(_lastBlowerOutput, DEC);
    Serial_nl();
#endif
  }
  else
    _feedvoltLastOutput = _lastBlowerOutput;

  blowerWrite(_feedvoltLastOutput);
}

inline unsigned char FeedvoltToAdc(float v)
{
  // Calculates what an 8 bit ADC value would be for the given voltage
  const unsigned long R1 = 22000;
  const unsigned long R2 = 68000;
  // Scale the voltage by the voltage divder
  // v * R1 / (R1 + R2) = pV
  // Scale to ADC assuming 3.3V reference
  // (pV / 3.3) * 256 = ADC
  return ((v * R1 * 256) / ((R1 + R2) * 3.3f));
}

inline void GrillPid::commitFanOutput(void)
{
  unsigned char newFanSpeed;
  if (_pidOutput < _fanActiveFloor)
    newFanSpeed = 0;
  else
  {
    // _fanActiveFloor should be constrained to 0-99 to prevent a divide by 0
    unsigned char range = 100 - _fanActiveFloor;
    unsigned char max = getFanCurrentMaxSpeed();
    newFanSpeed = (unsigned int)(_pidOutput - _fanActiveFloor) * max / range;
  }

  /* For anything above _minFanSpeed, do a nomal PWM write.
     For below _minFanSpeed we use a "long pulse PWM", where
     the pulse is 10 seconds in length.  For each percent we are
     emulating, run the fan for one interval. */
  _longPwmRemaining = 0;
  if (newFanSpeed >= _fanMinSpeed)
    _longPwmTmr = 0;
  else
  {
    unsigned int runningDur = _longPwmTmr * TEMP_MEASURE_PERIOD;
    unsigned int targetDur = (TEMP_LONG_PWM_CNT * TEMP_MEASURE_PERIOD) / _fanMinSpeed * newFanSpeed;
    if (targetDur > runningDur)
    {
      newFanSpeed = _fanMinSpeed;
      _longPwmRemaining = targetDur - runningDur;
      //SerialX.print("HMLG,"); SerialX.print("L:"); SerialX.print(_longPwmRemaining, DEC); Serial_nl();
    }
    else
      newFanSpeed = 0;

    if (++_longPwmTmr > (TEMP_LONG_PWM_CNT - 1))
      _longPwmTmr = 0;
  }  /* long PWM */

  if (bit_is_set(_outputFlags, PIDFLAG_INVERT_FAN))
    newFanSpeed = _fanMaxSpeed - newFanSpeed;

  // 0 is always 0
  _fanPct = newFanSpeed;
  if (_fanPct == 0)
    _lastBlowerOutput = 0;
  else
  {
    bool needBoost = _lastBlowerOutput == 0;
    if (bit_is_set(_outputFlags, PIDFLAG_FAN_FEEDVOLT))
      _lastBlowerOutput = mappct(_fanPct, FeedvoltToAdc(5.0f), FeedvoltToAdc(12.1f));
    else
      _lastBlowerOutput = mappct(_fanPct, 0, 255);
#if (TEMP_OUTADJUST_CNT > 0)
    // If going from 0% to non-0%, turn the blower fully on for one period
    // to get it moving (boost mode)
    if (needBoost)
    {
      blowerWrite(255);
      // give the FFEEDBACK control a high starting point so when it reads
      // for the first time and sees full voltage it doesn't turn off
      _feedvoltLastOutput = 128;
      return;
    }
#endif
  }
  adjustFeedbackVoltage();
}

unsigned int GrillPid::getServoStepNext(unsigned int curr)
{
#if defined(GRILLPID_SERVO_ENABLED)
  const unsigned int SERVO_STEP = uSecToTicks(15U);
  const unsigned int SERVO_HOLD_SECS = 2U;

  // Hold the servo for SERVO_HOLD_SECS seconds then turn off on the next period
  // when the output is off (allow the damper to close before turning off)
  if (_servoStepTicks >= (SERVO_HOLD_SECS * 1000000UL / SERVO_REFRESH)
    && _pidMode == PIDMODE_OFF)
    return 0;

  // If at or close to target, snap to target
  // curr is 0 on first interrupt
  if (DIFFMAX(_servoTarget, curr, SERVO_STEP) || curr == 0)
  {
    ++_servoStepTicks;
    return _servoTarget;
  }
  // Else slew toward target
  else if (_servoTarget > curr)
    return curr + SERVO_STEP;
  else
    return curr - SERVO_STEP;
#endif
}

inline void GrillPid::commitServoOutput(void)
{
#if defined(GRILLPID_SERVO_ENABLED)
  // Servo is open 0% at 0 PID output and 100% at _servoActiveCeil PID output
  if (_pidOutput >= _servoActiveCeil)
    _servoPct = 100;
  else
    _servoPct = (unsigned int)_pidOutput * 100U / _servoActiveCeil;

  if (bit_is_set(_outputFlags, PIDFLAG_INVERT_SERVO))
    _servoPct = 100 - _servoPct;

  // Get the output position in 10x usec by LERPing between min and max
  unsigned char output;
  output = mappct(_servoPct, _servoMinPos, _servoMaxPos);
  unsigned int targetTicks = uSecToTicks(10U * output);
#if defined(SERVO_MIN_THRESH)
  if (_servoHoldoff < 0xff)
    ++_servoHoldoff;
  // never pulse the servo if change isn't needed
  if (_servoTarget == targetTicks)
    return;

  // and only trigger the servo if a large movement is needed or holdoff expired
  boolean isBigMove = !DIFFMAX(_servoTarget, targetTicks, uSecToTicks(SERVO_MIN_THRESH));
  if (isBigMove || _servoHoldoff > SERVO_MAX_HOLDOFF)
#endif
  {
    _servoStepTicks = 0;
    _servoTarget = targetTicks;
    _servoHoldoff = 0;
  }
#endif
}

inline void GrillPid::commitPidOutput(void)
{
  calcExpMovingAverage(PIDOUTPUT_AVG_SMOOTH, &PidOutputAvg, _pidOutput);
  commitFanOutput();
  commitServoOutput();
}

boolean GrillPid::isAnyFoodProbeActive(void) const
{
  unsigned char i;
  for (i=TEMP_FOOD1; i<TEMP_COUNT; i++)
    if (Probes[i]->hasTemperature())
      return true;
      
  return false;
}
  
void GrillPid::resetLidOpenResumeCountdown(void)
{
  setPidMode(PIDMODE_RECOVERY);
  LidOpenResumeCountdown = _lidOpenDuration;
}

void GrillPid::setSetPoint(int value)
{
  setPidMode(PIDMODE_STARTUP);
  _setPoint = value;
}

void GrillPid::setPidOutput(int value)
{
  setPidMode(PIDMODE_MANUAL);
  _pidOutput = constrain(value, 0, 100);
}

void GrillPid::setPidMode(unsigned char mode)
{
  _pidMode = mode;
  LidOpenResumeCountdown = 0;
  _pidOutput = 0;
}

void GrillPid::setPidConstant(unsigned char idx, float value)
{
  Pid[idx] = value;
  if (idx == PIDI && value == 0)
    _pidCurrent[PIDI] = 0;
}

void GrillPid::setLidOpenDuration(unsigned int value)
{
  _lidOpenDuration = (value > LIDOPEN_MIN_AUTORESUME) ? value : LIDOPEN_MIN_AUTORESUME;
}

boolean GrillPid::lidModeShouldActivate(int tempDiff) const
{
  // If the pit temperature has been reached
  // and if the pit temperature is [lidOpenOffset]% less that the setpoint
  // and if the fan has been running less than 90% (more than 90% would indicate probable out of fuel)
  // Note that the code assumes we're not currently counting down
  return (LidOpenOffset > 0)
    && isPitTempReached()
    && ((tempDiff * 100 / _setPoint) >= (int)LidOpenOffset)
    && ((int)PidOutputAvg < 90);
}

void GrillPid::reportStatus(void) const
{
#if defined(GRILLPID_SERIAL_ENABLED)
  print_P(PSTR("HMSU" CSV_DELIMITER));
  if (isDisabled())
    Serial_char('U');
  else if (isManualOutputMode())
    Serial_char('-');
  else
    SerialX.print(getSetPoint(), DEC);
  Serial_csv();

  // Always output the control probe in the first slot, usually TEMP_PIT
  Probes[TEMP_CTRL]->status();
  // The rest of the probes go in order, and one may be a duplicate of TEMP_CTRL
  for (unsigned char i = TEMP_FOOD1; i<TEMP_COUNT; ++i)
    Probes[i]->status();

  SerialX.print(getPidOutput(), DEC);
  Serial_csv();
  SerialX.print((int)PidOutputAvg, DEC);
  Serial_csv();
  SerialX.print(LidOpenResumeCountdown, DEC);
  Serial_csv();
  SerialX.print(getFanPct(), DEC);
  Serial_csv();
  SerialX.print(getServoPct(), DEC);
  Serial_nl();

  if (_autoreportInternals)
    reportInternals();
#endif
}

boolean GrillPid::doWork(void)
{
  unsigned int elapsed = millis() - _lastWorkMillis;
  if (_longPwmRemaining && elapsed > _longPwmRemaining)
  {
    blowerWrite(bit_is_set(_outputFlags, PIDFLAG_INVERT_FAN) ? _fanMaxSpeed : 0);
    _longPwmRemaining = 0;
    _lastBlowerOutput = 0;
  }

#if (TEMP_OUTADJUST_CNT > 0)
  if (elapsed > (_periodCounter * (TEMP_MEASURE_PERIOD / TEMP_OUTADJUST_CNT)))
  {
    ++_periodCounter;
    adjustFeedbackVoltage();
  }
#endif

  if (elapsed < TEMP_MEASURE_PERIOD)
    return false;

  _periodCounter = 1;
  _lastWorkMillis = millis();

#if defined(GRILLPID_CALC_TEMP) 
  _alarmId = ALARM_ID_NONE;
  for (unsigned char i=0; i<TEMP_COUNT; i++)
  {
    if (Probes[i]->getProbeType() == PROBETYPE_INTERNAL ||
        Probes[i]->getProbeType() == PROBETYPE_TC_ANALOG)
      Probes[i]->calcTemp(analogReadOver(Probes[i]->getPin(), 10+TEMP_OVERSAMPLE_BITS));

    Probes[i]->processPeriod();

    if (Probes[i]->Alarms.Ringing[ALARM_IDX_LOW])
      _alarmId = MAKE_ALARM_ID(i, ALARM_IDX_LOW);
    else if(Probes[i]->Alarms.Ringing[ALARM_IDX_HIGH])
      _alarmId = MAKE_ALARM_ID(i, ALARM_IDX_HIGH);
  }

  if (_pidMode <= PIDMODE_AUTO_LAST)
  {
    // Always calculate the output
    // calcPidOutput() will bail if it isn't supposed to be in control
    calcPidOutput();
    
    int tempDiff = _setPoint - (int)Probes[TEMP_CTRL]->Temperature;
    if ((tempDiff <= 0) &&
      (_lidOpenDuration - LidOpenResumeCountdown >= LIDOPEN_MIN_AUTORESUME))
    {
      // When we first achieve temperature, reduce any I sum we accumulated during startup
      // If we actually neded that sum to achieve temperature we'll rebuild it, and it
      // prevents bouncing around above the temperature when you first start up
      if (_pidMode == PIDMODE_STARTUP)
      {
        _pidCurrent[PIDI] *= 0.50f;
      }
      _pidMode = PIDMODE_NORMAL;
      LidOpenResumeCountdown = 0;
    }
    else if (LidOpenResumeCountdown != 0)
    {
      LidOpenResumeCountdown = LidOpenResumeCountdown - (TEMP_MEASURE_PERIOD / 1000);
    }
    else if (lidModeShouldActivate(tempDiff))
    {
      resetLidOpenResumeCountdown();
    }
  }   /* if !manualFanMode */
#endif

  commitPidOutput();
  return true;
}

void GrillPid::reportInternals(void) const
{
#if defined(GRILLPID_SERIAL_ENABLED)
  TempProbe const* const pit = Probes[TEMP_CTRL];
  if (pit->hasTemperature())
  {
    print_P(PSTR("HMPS" CSV_DELIMITER));
    for (unsigned char i=PIDB; i<=PIDD; ++i)
    {
      SerialX.print(_pidCurrent[i], 2);
      Serial_csv();
    }

    SerialX.print(pit->Temperature - pit->TemperatureAvg, 2);
    Serial_nl();
  }
#endif
}

void GrillPid::setUnits(char units)
{
  switch (units)
  {
    case 'A':
    case 'C':
    case 'F':
    case 'R':
      _units = units;
      // Clear the TemperatureAvg to prevent D term jumps on the pit probe
      Probes[TEMP_CTRL]->resetTemperatureAvg();
      break;
    case 'O': // Off
      setPidMode(PIDMODE_OFF);
      break;
  }
}
