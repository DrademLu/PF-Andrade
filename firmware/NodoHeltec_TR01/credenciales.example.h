// credenciales.example.h -- plantilla. Copiar como credenciales.h (excluido por .gitignore) y completar.
// Copiar los valores tal como los muestra ChirpStack (MSB primero).
#pragma once

// JoinEUI del laboratorio (el mismo para todos los nodos)
#define JOIN_EUI  0x70B3D57ED0000010ULL

// AppKey: ChirpStack -> Applications -> dispositivo de la Heltec -> OTAA keys -> Application key
// Ejemplo: si ChirpStack muestra 0011...EEFF, se escribe 0x00, 0x11, ..., 0xEE, 0xFF
// Mientras quede en ceros, el nodo solo imprime su DevEUI (pantalla y serie) y no intenta unirse.
// El DevEUI se deriva de la MAC de la placa; el firmware avisa si no coincide con DEVEUI_ESPERADO.
#define APP_KEY   0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, \
                  0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
