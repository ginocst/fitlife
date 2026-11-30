/* Registro de socios. Las validaciones se aplican en el backend. */
void soloVisitantes();

$("#formulario").addEventListener("submit", async (e) => {
  e.preventDefault();
  const datos = Object.fromEntries(new FormData(e.target));
  sesion.borrar();
  const r = await api("/api/auth/registro/", { method: "POST", body: datos, auth: false });
  if (!r.ok) {
    aviso(errorTexto(r), false);
    return;
  }
  sesion.guardar(r.data);
  location.href = "panel.html";
});
