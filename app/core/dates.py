from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def today() -> date:
    """El día de hoy en la zona horaria de la app.

    Los servidores suelen estar en UTC: con date.today(), una cena cargada a las
    22 en Argentina quedaría registrada en el día siguiente.
    """
    return datetime.now(ZoneInfo(get_settings().timezone)).date()
