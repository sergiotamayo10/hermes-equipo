# Hermes para el equipo

Un asistente personal en Telegram, uno por persona. Cada quien lo instala en su propia cuenta de Railway, con su propio modelo de IA, y conecta su propio Google. Nadie más ve sus conversaciones, su correo ni su calendario.

**Para instalarlo, sigue la guía: [docs/GUIA.md](docs/GUIA.md).** Toma unos 20 minutos y no hace falta programar.

## Qué incluye

- **Calendario de Google:** ver, crear y mover eventos; avisos antes de cada reunión. Borrar o invitar a otras personas pide confirmación.
- **Correo de Gmail:** leer (solo lectura) y enviar. Antes de enviar siempre muestra el borrador y espera un «sí».
- **Bienvenida:** en la primera conversación, el asistente se presenta y hace una entrevista corta para conocer a su dueño.
- **Habilidades de trabajo:** resumen de la mañana, revisión de correo, notas de reunión, cotizaciones, respuestas a clientes, presentaciones y tono de escritura propio.
- **Reglas de seguridad:** solo obedece a su dueño, no revela claves, no gasta dinero, ignora a desconocidos y deja un registro de lo que envía.

Las herramientas de Google corren en el servidor de cada persona. Los permisos se guardan en su volumen, con acceso restringido, y nunca llegan al modelo de IA.

## Cómo está hecho

Es una plantilla de Railway para [Hermes Agent](https://github.com/NousResearch/hermes-agent), de Nous Research. Un solo contenedor sirve la página de configuración (`/setup`) y supervisa al agente.

| Carpeta | Contenido |
|---|---|
| `server.py`, `templates/` | Página de configuración y supervisor del agente |
| `template_helpers/google_connect.py` | Conexión de cuentas de Google desde la página de configuración |
| `google_tools/` | Herramientas de calendario y correo (servidores MCP) |
| `seed/` | Personalidad (`SOUL.md`), memoria inicial y habilidades que se copian al primer arranque |
| `patches/` | Correcciones propias sobre Hermes |
| `tests/` | Pruebas |
| `docs/` | Guía de instalación, referencia técnica y endurecimiento |

Más detalle, en inglés: [docs/REFERENCIA-TECNICA.md](docs/REFERENCIA-TECNICA.md) y [docs/OPERATOR_SETUP.md](docs/OPERATOR_SETUP.md).

## Créditos y licencia

Basado en [praveen-ks-2001/hermes-agent-template](https://github.com/praveen-ks-2001/hermes-agent-template) (licencia MIT, ver [LICENSE](LICENSE)). Hermes Agent es de [Nous Research](https://nousresearch.com/).
