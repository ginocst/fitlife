"""Formatos de fecha para el idioma es-CL: dd/mm/aa."""

DATE_FORMAT = SHORT_DATE_FORMAT = "d/m/y"
DATETIME_FORMAT = SHORT_DATETIME_FORMAT = "d/m/y H:i"

# El primer formato es el que muestran los campos de fecha; los demás también se aceptan.
DATE_INPUT_FORMATS = ["%d/%m/%y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]
