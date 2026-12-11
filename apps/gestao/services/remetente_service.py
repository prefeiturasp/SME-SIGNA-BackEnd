"""Serviço de remetentes.

Contém a consulta dos remetentes (quem assina as portarias) exibidos na
tela "Gestão de remetentes", a resolução dos dados vigentes numa data e a
edição, que grava uma nova versão com período de vigência opcional.
"""

from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Prefetch, QuerySet
from django.utils import timezone

from apps.gestao.models.remetente import Remetente, RemetenteVersao
from apps.usuarios.models import User


class RemetenteService:
    """Serviço de negócio para manipular remetentes."""

    @staticmethod
    def listar() -> QuerySet[Remetente]:
        """Retorna o queryset de remetentes cadastrados.

        As versões vêm pré-carregadas para a resolução dos dados vigentes.

        Returns:
            QuerySet: Remetentes na ordem padrão do modelo.

        """
        return Remetente.objects.prefetch_related(
            Prefetch("versoes", queryset=RemetenteVersao.objects.all())
        )

    @staticmethod
    def versao_vigente(
        remetente: Remetente, data: date | None = None
    ) -> RemetenteVersao | None:
        """Retorna a versão vigente do remetente na data.

        Entre as versões que cobrem a data, vale a gravada por último.

        Args:
            remetente: Remetente consultado.
            data: Data de referência; hoje, se omitida.

        Returns:
            RemetenteVersao | None: Versão vigente; None sem versão que
            cubra a data.

        """
        data = data or timezone.localdate()
        # `versoes` vem na ordem do modelo: a mais recente primeiro.
        return next(
            (v for v in remetente.versoes.all() if v.vale_em(data)), None
        )

    @classmethod
    def dados_vigentes(
        cls, remetente: Remetente, data: date | None = None
    ) -> dict[str, str]:
        """Retorna os dados do remetente vigentes na data.

        Args:
            remetente: Remetente consultado.
            data: Data de referência; hoje, se omitida.

        Returns:
            dict: Campos editáveis da versão vigente ou, sem ela, os do
            próprio remetente.

        """
        versao = cls.versao_vigente(remetente, data)
        return (versao or remetente).dados()

    @classmethod
    @transaction.atomic
    def atualizar(
        cls,
        remetente: Remetente,
        dados: dict[str, Any],
        responsavel: User | None = None,
    ) -> Remetente:
        """Grava uma nova versão dos dados do remetente.

        Campos ausentes em `dados` mantêm o valor vigente hoje. Sem
        período, a versão vale de hoje em diante por tempo indeterminado.

        Args:
            remetente: Remetente editado.
            dados: Campos editáveis e, opcionalmente, `data_inicio` e
                `data_fim`.
            responsavel: Usuário que fez a alteração.

        Returns:
            Remetente: O remetente, com as versões recarregadas.

        """
        dados = dict(dados)
        data_inicio = dados.pop("data_inicio", None) or timezone.localdate()
        data_fim = dados.pop("data_fim", None)

        valores = cls.dados_vigentes(remetente)
        valores.update(
            {
                campo: valor
                for campo, valor in dados.items()
                if campo in Remetente.CAMPOS_EDITAVEIS
            }
        )

        RemetenteVersao.objects.create(
            remetente=remetente,
            data_inicio=data_inicio,
            data_fim=data_fim,
            responsavel=responsavel,
            **valores,
        )

        return cls.listar().get(pk=remetente.pk)
