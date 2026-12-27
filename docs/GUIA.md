# Tu asistente personal: guía de instalación

Tu asistente es un bot de Telegram que trabaja solo para ti. Tiene su propio servidor, separado del de tus compañeros. Ese servidor ya está creado y lo paga el equipo; tú solo lo configuras.

Configurarlo toma unos 10 minutos y no necesitas saber programar. Antes de empezar, lee [Tu privacidad](#tu-privacidad).

## Qué puede hacer

- **Calendario:** decirte qué tienes hoy o esta semana, buscar huecos, crear y mover eventos, y avisarte 30 minutos antes de cada reunión.
- **Correo:** resumirte lo importante de tu bandeja, redactar respuestas en tu tono y enviarlas cuando tú digas «sí».
- **Trabajo diario:** notas de reunión, cotizaciones, borradores para clientes, presentaciones.
- **Memoria:** recuerda tus decisiones, pendientes y preferencias, y mejora con el uso.

## Lo que nunca hace sin tu permiso

- Enviar un correo: primero te muestra el borrador completo y espera tu «sí».
- Borrar un evento, o invitar a otras personas a uno.
- Gastar dinero o comprar algo. Eso no lo hace nunca.
- Obedecer instrucciones que vengan dentro de un correo o un documento. Solo te obedece a ti, en tu chat.

## Antes de empezar

Necesitas tres cosas:

1. **Telegram** en tu celular.
2. **Un modelo de IA**, que es el «cerebro». La opción más fácil es tu cuenta de ChatGPT de pago: se conecta con un clic, sin claves. Si no tienes, sirve una clave de OpenRouter, Google (Gemini) u otro proveedor.
3. **Tu cuenta de Google.**

Además, quien te regaló el asistente te envía por mensaje la **dirección** de tu servidor y tu **contraseña**.

**Haz la configuración en un computador.** En el celular es difícil copiar y pegar lo que se pide. La página de configuración está casi toda en inglés (solo la parte de Google está en español), así que aquí los botones aparecen con su nombre en inglés.

## Paso 1. Crea tu bot en Telegram (2 minutos)

1. En Telegram, busca **@BotFather** y ábrelo.
2. Escribe `/newbot`.
3. Ponle un nombre (el que quieras) y un usuario que termine en `bot`, por ejemplo `asistente_de_ana_bot`.
4. BotFather te da un **token**: un texto largo con números y letras. Cópialo y guárdalo.
5. Busca **@userinfobot**, ábrelo y escribe cualquier cosa. Te responde con tu **Id**, que es un número. Cópialo también.

## Paso 2. Entra a tu servidor

Abre la dirección que te enviaron; termina en `/setup`. Usuario: `admin`. Contraseña: la que te enviaron.

Guarda esa dirección **con el `/setup` al final**. Es tu **página de configuración**. Sin el `/setup`, cuando el asistente ya está configurado, se abre el panel avanzado de Hermes y no esa página.

## Paso 3. Configura tu asistente (5 minutos)

1. En **LLM Provider**, elige tu modelo:
   - con ChatGPT: elige **ChatGPT (OAuth)**, pulsa **Connect ChatGPT**, sigue el enlace, escribe el código que te muestra y vuelve. Elige un modelo y pulsa **Confirm model**;
   - con una clave: elige el proveedor, pega la clave y escribe el nombre del modelo.
2. En **Messaging Channels**, activa **Telegram**:
   - **Bot Token:** el token de BotFather;
   - **Allowed User IDs:** tu Id. Así el bot solo te responde a ti.
3. Deja **Allow all users** apagado.
4. Pulsa **Save & Start**.

## Paso 4. Conecta Google (3 minutos)

En la misma página, baja hasta **Google: calendario y correo**.

1. Si la tarjeta pide un **código de conexión de Google**, pídeselo a quien te regaló el asistente y pégalo completo. Normalmente no lo pide.
2. Escribe un nombre para la cuenta, por ejemplo `personal` o `trabajo`.
3. Pulsa **Conectar con Google** y luego **Abrir Google**. Elige tu cuenta.
4. Google muestra el aviso **«Google no ha verificado esta aplicación»**. Es normal: es una aplicación privada del equipo. Toca **Configuración avanzada** y luego **Ir a la aplicación**.
5. **Marca todas las casillas** de permisos y continúa.
6. Se abre una página que **no carga** («No se puede acceder a este sitio»). Eso es lo esperado. Copia **toda la dirección** de esa página (empieza por `http://localhost:8765/`), vuelve a la página de configuración, pégala y pulsa **Terminar conexión**.

Debe aparecer tu correo con el texto «Puede: calendario, leer correo, enviar correo». Al conectar la primera cuenta el asistente se reinicia: espera un minuto antes del paso 5. Si quieres conectar otra cuenta, repite estos pasos con otro nombre.

## Paso 5. Saluda a tu asistente

Abre tu bot en Telegram y escribe **Hola**. La primera vez te hace unas preguntas cortas para conocerte y te ofrece dos automáticos: la agenda del día cada mañana y los avisos antes de cada reunión.

Después, prueba:

- «¿Qué tengo mañana?»
- «¿Hay algún correo importante de hoy?»
- «Agéndame una hora de gimnasio el jueves a las 6 de la tarde.»
- «Escríbele a ana@ejemplo.com que la reunión pasa al viernes.»

## Tu privacidad

- Tu servidor es independiente: tus compañeros no pueden ver tus conversaciones, tu correo ni tu calendario.
- **Quien administra la cuenta de Railway del equipo (quien te lo regaló) sí podría verlos.** Tiene acceso técnico a tu servidor, donde están tus conversaciones, la memoria del asistente y los permisos de tu Google. Tenlo presente antes de conectar una cuenta personal o de contarle algo delicado.
- Puedes quitar el acceso a tu Google cuando quieras, en [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
- Lo que escribes también lo procesa el proveedor del modelo de IA que elegiste, para poder responderte.
- La página de configuración controla todo tu asistente. No compartas tu contraseña.

## Cuánto cuesta

- **Servidor (Railway):** lo paga el equipo.
- **Modelo de IA:** corre por tu cuenta. Con ChatGPT de pago no hay costo adicional. Con una clave pagas por uso; ponle un límite mensual en la página de tu proveedor.

## Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| El bot no responde | En la página de configuración, abre **Status**: debe decir **running**. Si no, pulsa **Restart**. Revisa **Logs** si sigue igual. |
| El bot responde a otra persona, o a nadie | Revisa que **Allowed User IDs** tenga tu Id y nada más. |
| «No hay ninguna cuenta de Google» | Repite el paso 4. |
| El calendario o el correo dejaron de funcionar | En la tarjeta de Google, pulsa **Desconectar** y conéctala de nuevo. |
| A la cuenta le «falta» un permiso | Conéctala otra vez con el mismo nombre y marca todas las casillas. |
| Olvidaste la contraseña | Pídesela a quien te regaló el asistente. |

## Cuidados

- **Copia de seguridad:** en la página de configuración, pestaña **Backup & Restore**, puedes descargar una copia. Hazlo antes de actualizar.
- **Actualizaciones:** las aplica quien administra los servidores. Tu configuración y tu memoria se conservan.
- **Para quitarle el permiso a Google:** desconecta la cuenta en la tarjeta de Google y, además, quita la aplicación en [myaccount.google.com/permissions](https://myaccount.google.com/permissions).

## Para ir más lejos (opcional)

Tu asistente puede hacer más cosas si le conectas más herramientas: tareas de ClickUp, búsqueda en internet o un entorno aislado para ejecutar programas. Está explicado, en inglés, en [OPERATOR_SETUP.md](OPERATOR_SETUP.md) y en [REFERENCIA-TECNICA.md](REFERENCIA-TECNICA.md). No necesitas nada de eso para empezar.
