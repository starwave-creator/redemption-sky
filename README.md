# Redemption Sky

Un fondo de escritorio para Ubuntu que sigue el día real: el sol, la luna, las estrellas y el clima de tu ciudad. Hecho para Redemption OS; funciona en Ubuntu 26.04 con GNOME.

![Ocho momentos del día](docs/images/moments.jpg)

## Instalar

```bash
cd /tmp
wget https://github.com/starwave-creator/redemption-sky/releases/latest/download/redemption-sky.deb
sudo apt install ./redemption-sky.deb
redemption-sky on
```

Desde ese momento arranca solo cada vez que inicias sesión.

## Usar

| Comando | Qué hace |
|---|---|
| `redemption-sky on` | Lo enciende, ahora y en cada inicio de sesión |
| `redemption-sky off` | Lo apaga y devuelve tu fondo anterior |
| `redemption-sky status` | Muestra si funciona, el sol, la luna y el clima |
| `redemption-sky location -13.53 -71.97 --name Cusco` | Cambia de ciudad (de fábrica: Lima) |
| `redemption-sky preview --at "2026-12-27 18:15" -o foto.png` | Guarda una imagen de cualquier momento sin tocar el escritorio |

Si eliges otro fondo en Configuración, Redemption Sky se apaga solo y respeta tu elección.

## Qué es real y qué es artístico

- **Real:** la altura del sol y de la luna, la fase de la luna, las estrellas que se ven mirando al oeste y el clima.
- **Artístico:** el tamaño del sol y de la luna, y que ambos crucen la pantalla de izquierda a derecha.
- El cielo cerrado se pinta en rosa y violeta, nunca en gris. No hay verde.

## Actualizar y quitar

Para actualizar, repite los pasos de instalación. Para quitarlo:

```bash
redemption-sky off
sudo apt remove redemption-sky
```

## Privacidad

Cada 30 minutos pide el clima a [Open-Meteo](https://open-meteo.com/) y le envía la ubicación redondeada a dos decimales (cerca de 1 km). Nada más sale de tu PC. Sin internet muestra cielo despejado. El servicio gratuito es para uso no comercial.

## Si algo falla

```bash
redemption-sky status
journalctl --user -u redemption-sky -n 30
```

## Desarrollo

```bash
make test   # compila y corre las pruebas (gcc, python3-numpy, python3-pil)
make deb    # crea dist/redemption-sky_<versión>_amd64.deb
```

Al publicar una versión, sube el archivo con el nombre `redemption-sky.deb` para que el enlace de instalación siga funcionando.

Cómo está hecho: [docs/architecture.md](docs/architecture.md). Por qué: [docs/decisions.md](docs/decisions.md).

Licencia MIT. Materiales de terceros en [THIRD-PARTY.md](THIRD-PARTY.md).
