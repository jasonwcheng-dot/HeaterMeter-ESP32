// Type K thermocouple conversion, NIST ITS-90. Temperatures in C, voltages in mV.
#ifndef __THERMOCOUPLE_H__
#define __THERMOCOUPLE_H__

// Voltage of a thermocouple at t with its reference at 0C, for t from -50 to 120C
float typeKMillivolts(float t);
// Temperature for a voltage with the reference at 0C, from -5.8 to 54.8mV
float typeKCelsius(float mv);

#endif /* __THERMOCOUPLE_H__ */
