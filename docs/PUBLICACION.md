# Repositorio y publicación

El repositorio Git local está organizado y conserva el código base del ejercicio 6 y la evolución al proyecto final. La primera revisión es `6831ef5`. Los commits locales del asistente se atribuyen a Codex, no a una intervención manual del estudiante.

**Repositorio de entrega:** [ingCarlosBallesteros/proyecto-final-aerolineas](https://github.com/ingCarlosBallesteros/proyecto-final-aerolineas).

El repositorio se creó **privado**, después de que el usuario iniciara sesión en GitHub. La publicación utiliza Git para conservar los commits locales, sus autores y la comparación con el ejercicio original. Se incluyen código, pruebas, documentación, diagramas y capturas de datos ficticios; no se suben bases de datos de operación ni credenciales.

El docente necesitará acceso explícito al repositorio que se entregue; no se han añadido colaboradores automáticamente. La privacidad no impide trabajar en la entrega, pero el enlace por sí solo no concede acceso.

## Historial incluido

La carpeta de trabajo conserva `.git`. El paquete ZIP incluye `historial.git.bundle` con los commits; permite recuperar el repositorio sin conexión:

```sh
git clone historial.git.bundle Aero-con-historial
```

Para conectar una copia recuperada al repositorio de entrega:

```sh
git remote add origin https://github.com/ingCarlosBallesteros/proyecto-final-aerolineas.git
git push -u origin main
```

Utiliza la autenticación habitual de GitHub; no pegues tokens en documentos ni en el código. Si la copia ya tiene remoto `origin`, no lo vuelvas a añadir. Antes de subir cambios nuevos, revisa e integra el historial remoto: no uses un push forzado para sobrescribir trabajo existente.

La configuración de pruebas de GitHub Actions está en `.github/workflows/tests.yml`. Los resultados locales se encuentran en `evidence/tests.txt`; la ejecución remota se consulta en la pestaña Actions y no se sustituye por la evidencia local.

## Aplicación desplegada

La aplicación está publicada en **https://flycol.online**, con acceso protegido para el operador. [DESPLIEGUE.md](DESPLIEGUE.md) explica la instalación en Hostinger, las rutas de datos, los respaldos y las actualizaciones. La base empieza vacía; la entrega no expone bases de prueba o datos personales a Internet.
