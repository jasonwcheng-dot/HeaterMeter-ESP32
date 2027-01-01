// Lists from the original HeaterMeter pages
const COEFFS = [
  { n: 'ET-72/73', d: 'Maverick Industries', k: ['2.4723753e-04', '2.3402251e-04', '1.3879768e-07'] },
  { n: 'ET-732', d: 'Maverick Industries', k: ['5.2668241e-04', '2.0037400e-04', '2.5703090e-08'] },
  { n: 'ET-735', d: 'Maverick Industries', k: ['7.5714216e-4', '1.8829450e-4', '1.4440251e-9'] },
  { n: 'iGrill', d: 'iGrill Probe', k: ['0.7739251279e-3', '2.088025997e-4', '1.154400438e-7'] },
  { n: 'Inkbird', d: 'Models IBT-2X, IBT-4XS, IBT-6X', k: ['7.2323395e-4', '2.3971089e-4', '4.6889292e-8'] },
  { n: 'Thermoworks', d: 'Pro-Series Thermistor Probe', k: ['7.3431401e-4', '2.1574370e-4', '9.5156860e-8'] },
  { n: 'Vishay 10k', d: 'Part NTCLE203E3103FB0', k: ['1.14061e-3', '2.32134e-4', '9.63666e-8'] },
];
const LED_USES = [[0, 'Off'], [1, 'Alarm 0 Low'], [2, 'Alarm 0 High'], [3, 'Alarm 1 Low'], [4, 'Alarm 1 High'], [5, 'Alarm 2 Low'], [6, 'Alarm 2 High'], [7, 'Alarm 3 Low'], [8, 'Alarm 3 High'], [14, 'Any Alarm Ringing'], [9, 'RF Data Received'], [10, 'Lid Open'], [11, 'Output > 0%'], [13, 'Output = Max'], [12, 'Pit Temp Reached'], [15, 'Pit Startup Mode'], [16, 'Pit Recovery Mode'], [127, 'Unset']];
const SMS = [['', 'Choose'], ['txt.att.net', 'AT&T (has stopped)'], ['txt.bellmobility.ca', 'Bell / Solo'], ['sms.fido.ca', 'Fido'], ['text.mtsmobility.com', 'MTS'], ['messaging.nextel.com', 'Nextel'], ['smsx.plateaugsm.com', 'Plateau'], ['msg.fi.google.com', 'Project Fi'], ['sms.rogers.com', 'Rogers'], ['messaging.sprintpcs.com', 'Sprint'], ['tmomail.net', 'T-Mobile'], ['msg.telus.com', 'Telus / Koodo'], ['vtext.com', 'Verizon'], ['vmobl.com', 'Virgin US'], ['vmobl.ca', 'Virgin Canada'], ['txt.windmobile.ca', 'Wind Mobile'], ['other', 'Other']];
const SOUNDS = [['pushover', 'Default'], ['bike', 'Bike'], ['bugle', 'Bugle'], ['cashregister', 'Cash register'], ['classical', 'Classical'], ['cosmic', 'Cosmic'], ['falling', 'Falling'], ['gamelan', 'Gamelan'], ['incoming', 'Incoming'], ['intermission', 'Intermission'], ['magic', 'Magic'], ['mechanical', 'Mechanical'], ['pianobar', 'Piano bar'], ['siren', 'Siren'], ['spacealarm', 'Space alarm'], ['tugboat', 'Tug boat'], ['alien', 'Alien'], ['climb', 'Climb'], ['persistent', 'Persistent'], ['echo', 'Pushover Echo'], ['updown', 'Up down'], ['none', 'None Silent']];
// The pit's low after the last lid opening and the high after that, from rows of the log
function findPeaks(h) {
  const z = h.findLastIndex(r => r[6] < 0), end = h.length && h[h.length - 1][0]; if (z < 0 || end - h[z][0] < 600) return {};
  const seen = h.filter(r => r[2] != null), b = seen.filter(r => r[0] >= h[z][0] - 120 && r[0] <= h[z][0] + 600); if (!b.length) return {};
  const lo = b.reduce((p, r) => r[2] < p[2] ? r : p), hi = seen.filter(r => r[0] > lo[0] && r[0] < lo[0] + 3600).reduce((p, r) => r[2] > p[2] ? r : p, lo), half = hi[0] - lo[0];
  return { L: { time: lo[0], val: lo[2], trend: -1 }, H: { time: hi[0], val: hi[2], trend: 1, half, period: half * 2, amp: hi[2] - lo[2] } };
}
