// Decodificador de subida para ChirpStack v4 (Device profile -> Codec -> JavaScript functions).
// Práctica L10. Sirve para los perfiles Heltec-v3-ota-1 y PLC.
//  - FPort 1, 9 B : trama de la guía  VER|ALM_T|ALM_N, TEMP (décimas), NIV (décimas), TS Unix  (big-endian)
//  - FPort 10, 4 B: firmware PLC14/Nodo_PLC14 -> contador (16 b) + Vdd del RN2903 en mV (16 b)
function decodeUplink(input) {
  var b = input.bytes;

  if (b.length === 9) {
    if (((b[0] >> 4) & 0x0F) !== 1) { return { errors: ["version no soportada"] }; }
    var ts = ((b[5] << 24) >>> 0) + (b[6] << 16) + (b[7] << 8) + b[8];
    return { data: {
      temperatura:  ((b[1] << 8) | b[2]) / 10.0,
      nivel:        ((b[3] << 8) | b[4]) / 10.0,
      alarma_temp:  ((b[0] >> 3) & 0x01) === 1,
      alarma_nivel: ((b[0] >> 2) & 0x01) === 1,
      ts_nodo:      ts,
      ts_iso:       new Date(ts * 1000).toISOString()
    }};
  }

  if (b.length === 4 && input.fPort === 10) {
    return { data: {
      contador: (b[0] << 8) | b[1],
      vdd_mV:   (b[2] << 8) | b[3]
    }};
  }

  return { errors: ["longitud no soportada: " + b.length + " B en FPort " + input.fPort] };
}

function encodeDownlink(input) {
  return { fPort: 10, bytes: [] };
}
