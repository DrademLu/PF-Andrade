# Región `us915_1` de la pila l10 para un gateway de UN canal (LoPy4)

Archivo: `Practicas-Banco-Deet/tablero/run/pc/L10/configuration/chirpstack/region_us915_1.toml`
(la copia de trabajo de `run/`, que el banco no versiona).

El gateway LoPy4 (`lora_dashboard`) solo escucha **903,9 MHz (canal 8) con SF10/125 kHz**.
Hay que cambiar dos líneas de la sección `[regions.network]`:

```toml
    # ADR apagado: el LoPy4 solo escucha SF10 (DR0)
    adr_disabled=true

    # Gateway LoPy4 de un solo canal (903,9 MHz, SF10). Original: [8, 9, 10, 11, 12, 13, 14, 15, 65]
    enabled_uplink_channels=[8]
```

Después: `docker restart l10-chirpstack`.

## Por qué
- **`enabled_uplink_channels=[8]`**: con esto ChirpStack manda la máscara «solo canal 8» dentro del
  JoinAccept (CFList). El nodo deja de saltar entre los 8 canales de la sub-banda y todas sus tramas
  llegan al LoPy4. Con la lista original, 7 de cada 8 tramas se pierden.
- **`adr_disabled=true`**: con ADR, ChirpStack podría subir el nodo a SF7–SF9, que el LoPy4 no escucha.

## Volver a la HT-M7603 (8 canales)
La copia del archivo original está junto al modificado: `region_us915_1.toml.orig_8canales`.

```powershell
cd Practicas-Banco-Deet\tablero\run\pc\L10\configuration\chirpstack
Copy-Item region_us915_1.toml.orig_8canales region_us915_1.toml -Force
docker restart l10-chirpstack
```

En el nodo TR-01, poner `#define CANAL_UNICO -1` para volver a la sub-banda completa con ADR.
