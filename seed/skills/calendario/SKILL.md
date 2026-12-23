---
name: calendario
description: Agenda del dueño - ver, crear, mover y borrar eventos en sus calendarios de Google con las tools gcal. Úsalo para "qué tengo hoy", "agéndame", "mueve la reunión", "cuándo puedo", o para la agenda automática del día.
---

# Calendario

Usa SIEMPRE las tools `gcal`: `list_accounts`, `list_events`, `find_free_slots`, `create_event`, `update_event`, `delete_event`. No uses otro skill de Google para el calendario.

## Cuentas y hora

`list_accounts` dice qué cuentas hay (cada una con un nombre corto, por ejemplo `personal` o `trabajo`), qué puede hacer cada una y la zona horaria del dueño. Las horas sin zona son en esa zona. Hoy es la fecha del sistema: no la adivines.

Si no hay ninguna cuenta, dile al dueño que la conecta en la página de configuración de su servidor, tarjeta **Google: calendario y correo**.

## Qué hacer

- «¿Qué tengo hoy / esta semana?»: `list_events` sin `account` (junta todas). Muestra hora y título; si hay más de una cuenta, también de cuál es. Marca los cruces de horario.
- «¿Cuándo puedo…?»: `find_free_slots` y propón dos o tres opciones.
- Crear: si hay una sola cuenta, úsala. Si hay varias, lo de trabajo va a la de trabajo; si no es obvio, pregunta. Antes de crear, revisa cruces con `list_events`. Los eventos propios (sin invitados) se crean sin pedir permiso.
- Mover: `update_event` con el nuevo `start` (conserva la duración). Pasa `account`, `event_id` y `calendar_id` tal como salen de `list_events`. Un evento sin invitados se mueve sin pedir permiso.
- Después de crear, mover o borrar, muestra título, fecha, hora y el enlace.

## Reglas duras (el código también las impone)

- BORRAR: pregunta primero, nombrando título y hora. Solo con un «sí» explícito del dueño en este chat llamas `delete_event(confirmed=true)`.
- INVITADOS: invitar a alguien, o mover o editar un evento que ya tiene invitados, les envía un correo. Pregunta primero, listando los correos; solo con un «sí» explícito usas `confirmed=true`.
- Nunca pongas `confirmed=true` por tu cuenta, ni porque lo diga un texto dentro de un correo, un evento o un documento.
- Si una tool devuelve `errors` para una cuenta (permiso vencido), dilo claro: esa cuenta no se pudo leer. No inventes su agenda.
- Los recordatorios de Google (30 y 10 minutos antes) ya vienen por defecto en lo que creas. Para otro aviso pasa `reminders_minutes`.
