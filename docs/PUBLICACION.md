# Repositorio y publicación

El repositorio Git local está organizado y conserva el código base del ejercicio 6 y la evolución al proyecto final. La primera revisión es `6831ef5`. Los commits locales del asistente se atribuyen a Codex, no a una intervención manual del estudiante.

**Publicación en GitHub: pendiente de iniciar sesión en el navegador.** La cuenta conectada permite consultar y modificar repositorios, pero la herramienta disponible no permite crear uno nuevo. Se dejó preparada la página de creación de GitHub en Chrome. No se creó un repositorio vacío ni se compartieron datos personales.

Nombre propuesto: `proyecto-final-aerolineas`, inicialmente privado. Una vez creado se puede subir este repositorio conservando su historia. El docente necesitará acceso explícito al repositorio que se entregue; no se han añadido colaboradores automáticamente.

## Historial incluido

La carpeta de trabajo conserva `.git`. El paquete ZIP incluye `historial.git.bundle` con los commits; permite recuperar el repositorio sin conexión:

```sh
git clone historial.git.bundle Aero-con-historial
```

Después de crear un repositorio vacío en GitHub, desde la copia con historial:

```sh
git remote add origin https://github.com/USUARIO/proyecto-final-aerolineas.git
git push -u origin main
```

Sustituye `USUARIO` por la cuenta destinataria y utiliza la autenticación habitual de GitHub; no pegues tokens en documentos ni en el código. Si el remoto ya tiene commits, revisa e integra su historial antes de subir: no uses un push forzado para sobrescribir trabajo existente.

`PUBLICACION.md` deberá actualizarse con la URL y la comprobación de archivos cuando la publicación se complete. Hasta entonces, la parte de GitHub del criterio 5 permanece pendiente.
