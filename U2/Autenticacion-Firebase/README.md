# Portal de autenticación y autorización con Firebase

Aplicación web en español que permite crear cuentas e iniciar sesión con correo/contraseña o Google. Firebase Authentication gestiona la identidad, FastAPI verifica los ID tokens y aplica autorización por roles. El rol `admin` se concede únicamente al correo configurado en `ADMIN_EMAIL`; las demás cuentas reciben el rol `user`.

## Tecnologías

- **FastAPI** y **Uvicorn** para la API y el servidor web.
- **Firebase Authentication** y **Firebase Admin SDK** para autenticación, verificación de tokens, custom claims y consulta de usuarios.
- **Jinja2** para servir la página web.
- **Firebase JS SDK 10** y **TailwindCSS** desde CDN para la interfaz.
- **Docker Compose** para ejecutar la aplicación.

## Configuración de Firebase

1. En [Firebase Console](https://console.firebase.google.com/), crea un proyecto o selecciona uno existente.
2. En **Authentication → Sign-in method**, habilita **Correo electrónico/contraseña** y **Google**. Agrega el dominio donde abrirás la aplicación en **Authentication → Settings → Authorized domains** (para desarrollo local, agrega `localhost` si no aparece).
3. En **Project settings → General → Your apps**, registra una aplicación web. Copia los valores de configuración del SDK web.
4. Copia `.env.example` a `.env` y reemplaza los valores de Firebase:

   ```dotenv
   FIREBASE_API_KEY=...
   FIREBASE_AUTH_DOMAIN=tu-proyecto.firebaseapp.com
   FIREBASE_PROJECT_ID=tu-proyecto
   FIREBASE_STORAGE_BUCKET=tu-proyecto.firebasestorage.app
   FIREBASE_MESSAGING_SENDER_ID=...
   FIREBASE_APP_ID=...
   ADMIN_EMAIL=admin@espe.edu.ec
   GOOGLE_APPLICATION_CREDENTIALS=/app/firebase-admin-key.json
   ```

   La configuración de la aplicación web es pública por diseño; protege el acceso a tus datos con reglas de Firebase y restricciones de API.
5. En **Project settings → Service accounts**, genera una clave privada para una cuenta de servicio y guárdala en la raíz del proyecto con el nombre `firebase-admin-key.json`. No la publiques ni la agregues a Git. El archivo está excluido por `.gitignore` y Docker lo monta en modo solo lectura.
6. La cuenta cuyo correo coincide con `ADMIN_EMAIL` recibirá el custom claim `role: "admin"` al llamar a un endpoint protegido. Las demás cuentas recibirán `role: "user"`. El rol se decide y verifica en el servidor; el usuario puede necesitar actualizar su token de Firebase para que el custom claim aparezca también en su token nuevo.

## Ejecutar con Docker Compose

Requiere Docker Desktop con Compose y los archivos `.env` y `firebase-admin-key.json` configurados.

```bash
docker compose up --build
```

Abre [http://localhost:8000](http://localhost:8000). Para detener la aplicación usa `Ctrl+C` y, si se ejecutó en segundo plano, `docker compose down`.

## API

FastAPI genera documentación interactiva automáticamente (Swagger UI), disponible en **[http://localhost:8000/docs](http://localhost:8000/docs)** una vez levantado el contenedor.

Endpoints disponibles:
- `GET /api/me`: requiere `Authorization: Bearer <Firebase ID token>` y devuelve correo, UID, nombre y rol.
- `GET /api/admin/dashboard`: requiere el mismo token y rol `admin`; devuelve información de demostración y la lista paginada de usuarios registrados. El resto recibe HTTP 403.

## Capturas de pantalla

### 1. Ejecución del contenedor con Docker
![Ejecución en Docker](docs/screenshots/1.EjecucionDocker.png)

### 2. Usuarios iniciales registrados en Firebase Console
![Usuarios registrados en Firebase](docs/screenshots/2.UsuariosRegistradosFirebase.png)

### 3. Pantalla de inicio de sesión
![Pantalla de Login](docs/screenshots/3.LogIn.png)

### 4. Perfil con rol Usuario (Acceso restringido al panel admin)
![Perfil de Usuario](docs/screenshots/4.PerfilUsuario.png)

### 5. Perfil con rol Administrador (Panel desbloqueado)
![Perfil de Administrador](docs/screenshots/5.PerfilAdmin.png)

### 6. Registro de nuevo usuario con correo y contraseña
![Crear usuario con correo](docs/screenshots/6.CrearUsuarioMetodoCorreo.png)

### 7. Perfil del usuario creado mediante correo y contraseña
![Perfil usuario creado por correo](docs/screenshots/7.PerfilUsuarioCreadoMetodoCorreo.png)

### 8. Inicio de sesión / registro mediante Google
![Crear usuario con Google](docs/screenshots/8.CrearUsuarioMetodoGoogle.png)

### 9. Perfil del usuario autenticado con Google
![Perfil usuario Google](docs/screenshots/9.PerfilUsuarioCreadoMetodoGoogle.png)

### 10. Nuevos usuarios reflejados en Firebase Console
![Nuevos usuarios en Firebase](docs/screenshots/10.NuevosUsuariosRegistradosFirebase.png)