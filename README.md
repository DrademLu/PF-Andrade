# PF — Del campo al ERP (Informática Industrial, Universidad de Cuenca)

Proyecto final, variante presencial: Modbus TCP (Controllino Mega), OPC UA (opcua-py + UaExpert),
LoRaWAN (ESP32 PLC 14 + RN2903 → HT-M7603 → ChirpStack), Node-RED y Odoo, sobre la pirámide CIM.

Autor del PF: Luis Antonio Andrade Matute. Los firmware de `firmware/` (diseño anterior, banco virtual) llevan su autoría en el encabezado.

- Plan vigente: [PLAN_PF.md](PLAN_PF.md) · Pruebas en el banco: [PRUEBAS_BANCO_FISICO.md](PRUEBAS_BANCO_FISICO.md) · Bitácora: [BITACORA.md](BITACORA.md) · Contexto para un agente: [CLAUDE.md](CLAUDE.md)
- Firmware: `firmware/Controllino_Bombeo`, `firmware/Nodo_Tanque_TR01` (copiar `credenciales.example.h` como `credenciales.h`)
- OPC UA: `opcua/objeto_Bombeo.json` · Node-RED: `nodered/flows.json` · Odoo: `odoo/odoo_setup.py`
- Arreglos del entorno: `parches/`

Este repositorio no contiene AppKeys ni contraseñas: `credenciales.h` está en `.gitignore` y las
credenciales de Odoo se leen de `nodered-data/odoo_credenciales.json` (fuera del repositorio).
