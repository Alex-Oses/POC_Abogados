from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from psycopg import Connection

from app.api.deps import connection, require_role
from app.schemas.users import Estado, Rol, UserListOut, UserOut, UserPatchIn
from app.services import users as service

router = APIRouter(prefix="/admin/users", tags=["administración"])


@router.get("", response_model=UserListOut, summary="Listar usuarios",
            description="Solo admin. Filtra por estado y por rol, y pagina de 20 en 20.")
def listar(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    estado: Estado | None = None,
    roles: Rol | None = None,
    _admin: dict = Depends(require_role("admin")),
    conexion: Connection = Depends(connection),
):
    items, total = service.listar(
        conexion, estado=estado, rol=roles, page=page, limit=limit
    )
    return {"items": items, "page": page, "limit": limit, "total": total}


@router.patch("/{usuario_id}", response_model=UserOut, summary="Cambiar roles o estado",
              description="Solo admin. Los campos que no se mandan se dejan como están.")
def actualizar(
    usuario_id: UUID,
    cambios: UserPatchIn,
    request: Request,
    admin: dict = Depends(require_role("admin")),
    conexion: Connection = Depends(connection),
):
    return service.actualizar(
        conexion,
        usuario_id,
        cambios.model_dump(exclude_unset=True),
        admin,
        request,
    )


@router.delete("/{usuario_id}/sessions", status_code=204,
               summary="Cerrar sus sesiones",
               description="Solo admin. Invalida todos los tokens abiertos de ese usuario.")
def revocar_sesiones(
    usuario_id: UUID,
    request: Request,
    admin: dict = Depends(require_role("admin")),
    conexion: Connection = Depends(connection),
) -> None:
    service.revocar_sesiones(conexion, usuario_id, admin, request)
