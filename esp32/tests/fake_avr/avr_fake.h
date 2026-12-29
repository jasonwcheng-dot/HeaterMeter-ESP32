// Pretend ATmega328P registers, so the unmodified v4.3 firmware can run on a PC.
#pragma once
#include <Arduino.h>
#include <type_traits>
#define NUM_ANALOG_INPUTS 6
#define DEFAULT 1
#define INTERNAL 3
#define ISR(v) extern "C" void v()
#define ATOMIC_BLOCK(x) 
#define bit_is_set(v, b) ((v) & (1 << (b)))
#define _BV(b) (1 << (b))
#define clockCyclesPerMicrosecond() 16
#define cli()
#define pinModeFast(p, m)
#define digitalWriteFast(p, v)
#define power_twi_disable()
#define PIN_SPI_SS 10
#undef pgm_read_word
#define pgm_read_word(p) (*(p))
enum { ACME, ADEN, ADATE, ADIE, ADPS2, ADPS1, ADPS0, ADSC, WGM13, WGM12, CS11, ICIE1, OCIE1B, OCIE1A, WGM21, WGM20, CS20, CS22, WDCE, WDE, WDTO_30MS, ACD, ADC5D, ADC4D, ADC3D, ADC2D, ADC1D, ADC0D };
extern volatile unsigned ICR1, OCR1A, OCR1B, TCNT1, TCCR1A, TCCR1B, TIMSK1, ADCSRA, ADCSRB, ADMUX, TCCR2A, TCCR2B, WDTCSR, ACSR, DIDR0;
extern unsigned fakeAdc[16];
#define ADC (fakeAdc[ADMUX & 0x0f])
inline void analogWrite(int, int) {}
inline void digitalWrite(int, int) {}
