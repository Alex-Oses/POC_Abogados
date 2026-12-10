from fastapi import APIRouter, Depends, Request, Response
from psycopg import Connection

from app.api.deps import connection, current_user
from app.core.config import settings
from app.middleware.auth import COOKIE
from app.middleware.limit_rate import limitar_login, limpiar_login
from app.schemas.auth import LoginIn, MeOut, PasswordChangeIn, TokenOut
from app.services import auth as service

router = APIRouter(prefix="/user", tags=["identidad"])


@router.post("/login", response_model=TokenOut, dependencies=[Depends(limitar_login)],
             summary="Entrar",
             description="Email y contraseña; devuelve el token Bearer y deja además una "
                         "cookie HttpOnly para las imágenes y el visor del original. 5 "
                         "intentos fallidos por minuto y usuario: después, 429.")
def login(datos: LoginIn, request: Request, response: Response,
          conexion: Connection = Depends(connection)):
    resultado = service.login(conexion, datos.email, datos.password, request)
    limpiar_login(request)
    # Además del Bearer: cookie HttpOnly y SameSite=Strict para <img> y el visor del original.
    response.set_cookie(COOKIE, resultado["access_token"], httponly=True, samesite="strict",
                        secure=settings.entorno != "desarrollo",
                        max_age=settings.session_horas_max * 3600, path="/")
    return resultado


@router.post("/logout", status_code=204, summary="Salir",
             description="Cierra la sesión del token: lo borra de la BD y elimina la cookie.")
def logout(
    request: Request,
    response: Response,
    usuario: dict = Depends(current_user),
    conexion: Connection = Depends(connection),
) -> None:
    service.logout(conexion, usuario, request)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=MeOut, summary="Usuario actual",
            description="Datos y roles del token con el que se llama (la app los usa para "
                        "pintar el menú).")
def me(usuario: dict = Depends(current_user)):
    return usuario


@router.post("/password/change", status_code=204, summary="Cambiar contraseña",
             description="Pide la contraseña actual. Al cambiarla, el resto de sesiones "
                         "del usuario deja de valer.")
def cambiar_password(
    datos: PasswordChangeIn,
    request: Request,
    usuario: dict = Depends(current_user),
    conexion: Connection = Depends(connection),
) -> None:
    service.cambiar_password(
        conexion, usuario, datos.password_actual, datos.password_nueva, request
    )
