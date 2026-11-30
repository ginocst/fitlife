"""Formatos de presentación compartidos."""


def pesos(monto):
    """Formatea un monto en pesos chilenos: 29990 -> '$29.990'."""
    return f"${monto:,.0f}".replace(",", ".")


def fecha_corta(fecha):
    """Formatea una fecha como dd/mm/aa: 29/11/26."""
    return fecha.strftime("%d/%m/%y")
