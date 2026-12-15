#!/bin/sh
# Secuencia de prueba de la protección de la EB-01 (nivel 0 + nivel 1).
# docker run --rm --network ot-lab_ot-lab -v "<ruta>/otlab:/w" python:3.12-slim sh /w/prueba_proteccion.sh
pip -q install pymodbus 2>/dev/null
C="python /w/campo.py"
date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
echo "--- 1 reposo"; $C presion 500; $C plc
echo "--- 2 marcha"; $C marcha; $C plc
echo "--- 3 presion 900 (disparo)"; $C presion 900; $C plc
echo "--- 4 rearme con 900 (no debe rearmar)"; $C rearme; $C plc
echo "--- 5 orden por red con alarma (debe ignorarse)"; $C orden 1
echo "--- 6 presion 750 + rearme (750 > 716: no rearma)"; $C presion 750; $C rearme; $C plc
echo "--- 7 presion 600 + rearme (rearma)"; $C presion 600; $C rearme; $C plc
echo "--- 8 orden por red = 1 (arranca)"; $C orden 1; $C estado
echo "--- 9 paro local"; $C paro; $C plc
date -u +"fin %Y-%m-%dT%H:%M:%SZ"
