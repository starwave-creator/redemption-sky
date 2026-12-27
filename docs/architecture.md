# Arquitectura

Un servicio de usuario dibuja una imagen, la pone como fondo y espera.

```
service.py ──> astro.py      sol, luna y hora sideral (fórmulas)
    │     ──> weather.py    Open-Meteo, con espera y suavizado
    │     ──> scene.py      momento + clima = imagen ──> palette.py
    │              └──────> native/render.c (píxeles)
    └────────> desktop.py   ajustes de GNOME ──> store.py (disco)
__main__.py    comandos on, off, status, location, preview
```

| Carpeta | Contenido |
|---|---|
| `src/redemption_sky` | El programa |
| `src/redemption_sky/data` | Siluetas del fondo aprobado y 4995 estrellas |
| `native` | El dibujante en C |
| `tests` | Pruebas y datos de referencia |
| `tools` | Generan `stars.f32` y la referencia astronómica |
| `packaging` | Servicio de systemd y paquete `.deb` |

## Reglas

- `scene.py` no conoce GNOME ni la red: con la misma hora y clima da la misma imagen.
- `desktop.py` es el único que cambia ajustes de GNOME.
- La estructura `Scene` de `scene.py` y `P` de `render.c` deben tener los mismos campos en el mismo orden.

## Ritmo

Cada minuto con el sol entre -12 y 20 grados; el resto, cada 5 minutos. Duerme en tramos de 15 segundos con la hora real, así se pone al día al despertar la PC.

## Archivos

| Ruta | Qué guarda |
|---|---|
| `~/.config/redemption-sky/config.json` | La ciudad |
| `~/.local/state/redemption-sky/state.json` | Encendido y tu fondo anterior |
| `~/.local/share/redemption-sky/sky-*.jpg` | Las dos últimas imágenes |

## Fallas previstas

| Falla | Qué pasa |
|---|---|
| Sin internet o respuesta mala | Mantiene el último clima 2 horas y luego pasa a despejado |
| PC suspendida | Se actualiza a los 15 segundos de volver, como máximo |
| Error al dibujar | Reintenta cada minuto; tras 10 seguidos, systemd lo reinicia |
| Corte de luz al guardar | El archivo anterior queda entero |
| Eliges otro fondo | Se apaga y no lo toca |
