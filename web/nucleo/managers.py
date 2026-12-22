from django.db import models
from django.db.models import Q

from nucleo.contexto import obter_orgao_id_atual


class OrgaoQuerySet(models.QuerySet):
    """QuerySet que restringe consultas ao órgão ativo em modo fail-closed."""

    def do_orgao(
        self,
        orgao_id: int | None,
        campo_orgao: str = "orgao_id",
        incluir_nulo: bool = False,
    ):
        if orgao_id is None:
            return self.none()
        if incluir_nulo:
            return self.filter(Q(**{campo_orgao: orgao_id}) | Q(**{f"{campo_orgao}__isnull": True}))
        return self.filter(**{campo_orgao: orgao_id})


class OrgaoManager(models.Manager):
    """Manager padrão multi-órgão com isolamento automático na camada de aplicação."""

    def __init__(self, campo_orgao: str = "orgao_id", incluir_nulo: bool = False):
        super().__init__()
        self.campo_orgao = campo_orgao
        self.incluir_nulo = incluir_nulo

    def get_queryset(self):
        orgao_id = obter_orgao_id_atual()
        return OrgaoQuerySet(self.model, using=self._db).do_orgao(
            orgao_id,
            campo_orgao=self.campo_orgao,
            incluir_nulo=self.incluir_nulo,
        )
