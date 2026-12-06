import reflex as rx

from .api import api
from .db.migrar import actualizar_bd
from .pages.dashboard import dashboard
from .pages.login import pagina_login
from .state.auth_state import AuthState
from .state.dashboard_state import DashboardState

# Aplica las migraciones que falten (la primera vez crea agrotech.db); no borra datos
actualizar_bd()

app = rx.App(
    api_transformer=api,
    # Tema oscuro verde para toda la app; los efectos (cristal, animaciones) en assets/agrotech.css
    theme=rx.theme(appearance="dark", accent_color="grass", gray_color="olive", radius="large"),
    stylesheets=["/agrotech.css"],
)
app.add_page(
    pagina_login,
    route="/login",
    title="Agrotech | Iniciar sesión",
    on_load=AuthState.comprobar_sesion,
)
for ruta in (
    "/redimensionar-sector/[parcela_id]/[sector_id]",
    "/parcelas/[parcela_id]/sectores/[sector_id]",
    "/dibujar-sectores/[parcela_id]",
    "/nueva-parcela/[paso]",
    "/parcelas/[parcela_id]",
    "/",
):
    app.add_page(
        dashboard,
        route=ruta,
        title="Agrotech | Panel de control",
        on_load=DashboardState.sincronizar_ruta,
    )
