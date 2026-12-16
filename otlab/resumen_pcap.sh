#!/bin/sh
# Resumen de las capturas: duración y conteo de tramas por protocolo/función.
# docker run --rm -v "<ruta>/evidencias/pcap:/cap" -v "<ruta>/otlab:/w" nicolaka/netshoot sh /w/resumen_pcap.sh [patrón]
for f in /cap/${1:-*}.pcap*; do
  echo "== $(basename "$f")"
  capinfos -a -e -c "$f" | tail -3
  case "$f" in
    *modbus*)
      tshark -r "$f" -d tcp.port==5020,mbtcp -Y mbtcp -T fields -e ip.src -e ip.dst -e modbus.func_code 2>/dev/null | sort | uniq -c ;;
    *opcua*)
      tshark -r "$f" -d tcp.port==4840,opcua -d tcp.port==50000,opcua -Y opcua -T fields -e ip.src -e ip.dst -e opcua.transport.type 2>/dev/null | sort | uniq -c | head -20 ;;
    *mqtt*)
      tshark -r "$f" -Y mqtt -T fields -e ip.src -e ip.dst -e mqtt.msgtype -e mqtt.topic 2>/dev/null | sort | uniq -c | head -20 ;;
    *udp1700*)
      # Semtech UDP: byte 3 = identificador (00 PUSH_DATA, 01 PUSH_ACK, 02 PULL_DATA, 03 PULL_RESP, 04 PULL_ACK, 05 TX_ACK)
      tshark -r "$f" -T fields -e ip.src -e ip.dst -e udp.length -e data.data 2>/dev/null \
        | awk '{ printf "%s -> %s  id=%s\n", $1, $2, substr($4, 7, 2) }' | sort | uniq -c
      echo "-- PUSH_DATA con rxpk (tramas de radio):"
      tshark -r "$f" -T fields -e frame.time -e data.data 2>/dev/null | while read -r d t h; do
        case "$h" in ????00*) echo "$h" | cut -c25- | xxd -r -p | grep -o '"rxpk".\{0,160\}' | sed "s/^/$d $t /" ;; esac
      done ;;
  esac
done
