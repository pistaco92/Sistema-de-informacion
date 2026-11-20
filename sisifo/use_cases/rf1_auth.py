"""
RF 1: Sign Up y Login de usuarios acorde a rol (administrador, repartidor, cliente).
"""

from django.contrib.auth import authenticate
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from sisifo.kpis import record_daily_visit
from sisifo.models import Sesion, User

VALID_ROLES = {
    User.ROLE_ADMINISTRADOR,
    User.ROLE_REPARTIDOR,
    User.ROLE_CLIENTE,
}


class AuthUseCaseError(Exception):
    def __init__(self, detail, status_code=400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def register_user(name, password, role=User.ROLE_CLIENTE, distance=None):
    """Registra un nuevo usuario validando el rol y encriptando la contraseña."""
    if not name or not password:
        raise AuthUseCaseError("Se requieren los campos 'name' y 'password'.", 400)

    normalized_role = str(role or User.ROLE_CLIENTE).strip().lower()
    if normalized_role not in VALID_ROLES:
        raise AuthUseCaseError(
            f"Rol inválido '{role}'. Roles permitidos: {', '.join(sorted(VALID_ROLES))}.",
            400,
        )

    if User.objects.filter(name=name).exists():
        raise AuthUseCaseError(f"El usuario '{name}' ya existe.", 409)

    user = User.objects.create(
        name=name,
        password=make_password(password),
        role=normalized_role,
        purchases=0,
        distance=distance,
    )
    return user


def authenticate_and_open_session(name, password):
    """Autentica al usuario (sincronizando desde auth_user si aplica) y abre una Sesion."""
    if not name or not password:
        raise AuthUseCaseError("Se requieren los campos 'name' y 'password'.", 400)

    user = User.objects.filter(name=name).first()
    if user is None:
        auth_user = authenticate(username=name, password=password)
        if auth_user is None:
            raise AuthUseCaseError("Credenciales inválidas.", 401)
        role = (
            User.ROLE_ADMINISTRADOR
            if (auth_user.is_superuser or auth_user.is_staff)
            else User.ROLE_CLIENTE
        )
        user = User.objects.create(
            name=auth_user.username,
            password=auth_user.password,
            role=role,
            purchases=0,
        )
    elif not (user.password == password or check_password(password, user.password)):
        raise AuthUseCaseError("Credenciales inválidas.", 401)

    sesion = Sesion.objects.create(user=user, is_active=True)
    record_daily_visit()
    return user, sesion


def close_active_session(sesion_id):
    """Cierra la sesión activa y detiene el registro de tiempos de respuesta."""
    if not sesion_id:
        raise AuthUseCaseError("No hay una sesión activa asociada.", 400)

    sesion = Sesion.objects.filter(sesion_id=sesion_id, is_active=True).first()
    if sesion is None:
        raise AuthUseCaseError("La sesión no existe o ya fue cerrada.", 404)

    sesion.is_active = False
    sesion.ended_at = timezone.now()
    sesion.save(update_fields=["is_active", "ended_at"])
    return sesion
