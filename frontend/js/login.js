/* Inicio de sesión: obtiene los tokens JWT a partir de las credenciales. */
void soloVisitantes();

$("#formulario").addEventListener("submit", async (e) => {
  e.preventDefault();
  const datos = Object.fromEntries(new FormData(e.target));
  sesion.borrar();
  const r = await api("/api/auth/token/", { method: "POST", body: datos, auth: false });
  if (!r.ok) {
    aviso(r.status === 401 ? "Correo o contraseña incorrectos." : errorTexto(r), false);
    return;
  }
  sesion.guardar(r.data);
  location.href = paginaInicial(await usuarioActual());
});
