# Tu asistente personal: guía de instalación

Tu asistente es un bot de Telegram que trabaja solo para ti. Vive en un servidor a tu nombre, así que tus conversaciones, tu correo y tu calendario no pasan por nadie más: ni por quien te lo regaló, ni por tus compañeros.

Instalarlo toma unos 20 minutos y no necesitas saber programar.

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

Necesitas cuatro cosas:

1. **Telegram** en tu celular.
2. **Una cuenta en Railway** ([railway.com](https://railway.com)), que es donde vive el servidor. El plan Hobby cuesta desde US$5 al mes; el plan gratuito no sirve porque apaga el servidor cuando no se usa.
3. **Un modelo de IA**, que es el «cerebro». La opción más fácil es tu cuenta de ChatGPT de pago: se conecta con un clic, sin claves. Si no tienes, sirve una clave de OpenRouter, Google (Gemini) u otro proveedor.
4. **Tu cuenta de Google** y el **código de conexión de Google** que te enviaron junto con el regalo (un texto que empieza por `{"installed":`).

## Paso 1. Crea tu bot en Telegram (2 minutos)

1. En Telegram, busca **@BotFather** y ábrelo.
2. Escribe `/newbot`.
3. Ponle un nombre (el que quieras) y un usuario que termine en `bot`, por ejemplo `asistente_de_ana_bot`.
4. BotFather te da un **token**: un texto largo con números y letras. Cópialo y guárdalo.
5. Busca **@userinfobot**, ábrelo y escribe cualquier cosa. Te responde con tu **Id**, que es un número. Cópialo también.

## Paso 2. Crea tu servidor en Railway (10 minutos, casi todo es espera)

1. Abre el enlace de instalación que te enviaron con el regalo.
2. Entra a tu cuenta de Railway y pulsa **Deploy**.
3. Espera a que termine. La primera vez tarda entre 8 y 12 minutos.
4. Cuando termine, abre el servicio y busca dos cosas:
   - la **dirección pública** de tu servidor (termina en `.up.railway.app`);
   - en la pestaña **Variables**, el valor de `ADMIN_PASSWORD`. Es tu contraseña. Guárdala en un lugar seguro.

## Paso 3. Configura tu asistente (5 minutos)

1. Abre la dirección de tu servidor en el navegador. Usuario: `admin`. Contraseña: la de `ADMIN_PASSWORD`.
2. En **LLM Provider**, elige tu modelo:
   - con ChatGPT: elige **ChatGPT (OAuth)**, pulsa **Connect ChatGPT**, sigue el enlace, escribe el código que te muestra y vuelve. Elige un modelo y pulsa **Confirm model**;
   - con una clave: elige el proveedor, pega la clave y escribe el nombre del modelo.
3. En **Messaging Channels**, activa **Telegram**:
   - **Bot Token:** el token de BotFather;
   - **Allowed User IDs:** tu Id. Así el bot solo te responde a ti.
4. Deja **Allow all users** apagado.
5. Pulsa **Save & Start**.

## Paso 4. Conecta Google (3 minutos)

En la misma página, baja hasta **Google: calendario y correo**.

1. Pega el **código de conexión de Google** completo.
2. Escribe un nombre para la cuenta, por ejemplo `personal` o `trabajo`.
3. Pulsa **Conectar con Google** y luego **Abrir Google**. Elige tu cuenta.
4. Google muestra el aviso **«Google no ha verificado esta aplicación»**. Es normal: es una aplicación privada del equipo. Toca **Configuración avanzada** y luego **Ir a la aplicación**.
5. **Marca todas las casillas** de permisos y continúa.
6. Se abre una página que **no carga** («No se puede acceder a este sitio»). Eso es lo esperado. Copia **toda la dirección** de esa página (empieza por `http://localhost:8765/`), vuelve a la página de configuración, pégala y pulsa **Terminar conexión**.

Debe aparecer tu correo con el texto «Puede: calendario, leer correo, enviar correo». Si quieres conectar otra cuenta, repite estos pasos con otro nombre.

## Paso 5. Saluda a tu asistente

Abre tu bot en Telegram y escribe **Hola**. La primera vez te hace unas preguntas cortas para conocerte y te ofrece dos automáticos: la agenda del día cada mañana y los avisos antes de cada reunión.

Después, prueba:

- «¿Qué tengo mañana?»
- «¿Hay algún correo importante de hoy?»
- «Agéndame una hora de gimnasio el jueves a las 6 de la tarde.»
- «Escríbele a ana@ejemplo.com que la reunión pasa al viernes.»

## Tu privacidad

- Todo se guarda en **tu** servidor de Railway: conversaciones, memoria y los permisos de Google.
- Quien te regaló el asistente no tiene tu contraseña ni acceso a tu servidor, y el código de conexión de Google no le da acceso a tu correo ni a tu calendario.
- Lo que escribes sí lo procesa el proveedor del modelo de IA que elegiste, para poder responderte. Revisa sus condiciones si manejas información delicada.
- La página de configuración controla todo tu asistente. No compartas la contraseña.

## Cuánto cuesta

- **Railway:** desde US$5 al mes. Puede ser un poco más según el uso.
- **Modelo de IA:** con ChatGPT de pago, nada adicional. Con una clave, pagas por uso; ponle un límite mensual en la página de tu proveedor.

## Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| El bot no responde | En la página de configuración, abre **Status**: debe decir que está corriendo. Si no, pulsa **Restart**. Revisa **Logs** si sigue igual. |
| El bot responde a otra persona, o a nadie | Revisa que **Allowed User IDs** tenga tu Id y nada más. |
| «No hay ninguna cuenta de Google» | Repite el paso 4. |
| El calendario o el correo dejaron de funcionar | En la tarjeta de Google, pulsa **Desconectar** y conéctala de nuevo. |
| A la cuenta le «falta» un permiso | Conéctala otra vez con el mismo nombre y marca todas las casillas. |
| Olvidaste la contraseña | Está en Railway, pestaña **Variables**, en `ADMIN_PASSWORD`. |

## Cuidados

- **Copia de seguridad:** en la página de configuración, pestaña **Backup & Restore**, puedes descargar una copia. Hazlo antes de actualizar.
- **Actualizaciones:** cuando haya mejoras, Railway te avisa en tu servicio. Tú decides cuándo aplicarlas.
- **Para quitarle el permiso a Google:** desconecta la cuenta en la tarjeta de Google y, además, quita la aplicación en [myaccount.google.com/permissions](https://myaccount.google.com/permissions).

## Para ir más lejos (opcional)

Tu asistente puede hacer más cosas si le conectas más herramientas: tareas de ClickUp, búsqueda en internet o un entorno aislado para ejecutar programas. Está explicado, en inglés, en [OPERATOR_SETUP.md](OPERATOR_SETUP.md) y en [REFERENCIA-TECNICA.md](REFERENCIA-TECNICA.md). No necesitas nada de eso para empezar.
