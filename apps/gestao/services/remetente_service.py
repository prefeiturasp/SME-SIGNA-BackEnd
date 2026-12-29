"""Serviço de remetentes.

Contém a consulta dos remetentes (quem assina as portarias) exibidos na
tela "Gestão de remetentes", a resolução dos dados vigentes numa data, a
edição, que grava uma nova versão com período de vigência opcional, e o
histórico de alterações exibido no painel "Histórico do remetente".
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from django.db import transaction
from django.db.models import Prefetch, QuerySet
from django.utils import timezone

from apps.gestao.models.remetente import Remetente, RemetenteVersao
from apps.usuarios.models import User

# Tipo de alteração exibido no histórico para cada campo editável.
TIPO_ALTERACAO_POR_CAMPO = {
    "nome_assinante": "Alteração de nome",
    "cargo": "Alteração de cargo",
    "orgao": "Alteração de órgão ou unidade",
    "descricao_introducao": (
        "Alteração da descrição do cargo para introduções"
    ),
    "setor_responsavel": "Alteração do setor responsável",
    "cabecalho_laudas": "Alteração do cabeçalho para laudas",
    "cabecalho_laudas_2": "Alteração do cabeçalho 2 para laudas",
    "cabecalho_folhas_info": "Alteração do cabeçalho para folhas info",
    "cabecalho_oficios": "Alteração do cabeçalho para ofícios",
    "rodape_oficios": "Alteração do rodapé para ofícios",
}

# Campos de uma linha cujo novo valor aparece como detalhe da alteração.
# Os cabeçalhos e o rodapé são textos longos e ficam sem detalhe.
CAMPOS_COM_DETALHE = frozenset(
    {
        "nome_assinante",
        "cargo",
        "orgao",
        "descricao_introducao",
        "setor_responsavel",
    }
)

TIPO_INSERCAO_VIGENCIA = "Inserção de data de vigência"


@dataclass(frozen=True)
class AlteracaoRemetente:
    """Linha do histórico do remetente."""

    data_alteracao: datetime
    alteracao: str
    detalhe: str | None
    responsavel: str | None


def _formatar_data(data: date) -> str:
    return data.strftime("%d/%m/%Y")


def _nome_do_responsavel(versao: RemetenteVersao) -> str | None:
    usuario = versao.responsavel
    if usuario is None:
        return None
    return usuario.name or usuario.username or None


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
            dados: Campos editáveis e, opcionalmente, `data_inicio`,
                `data_fim` e `motivo` do período.
            responsavel: Usuário que fez a alteração.

        Returns:
            Remetente: O remetente, com as versões recarregadas.

        """
        dados = dict(dados)
        data_inicio = dados.pop("data_inicio", None) or timezone.localdate()
        data_fim = dados.pop("data_fim", None)
        motivo = dados.pop("motivo", None)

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
            motivo=motivo,
            responsavel=responsavel,
            **valores,
        )

        return cls.listar().get(pk=remetente.pk)

    @staticmethod
    def _alteracao_do_periodo(versao: RemetenteVersao) -> tuple[str, str]:
        """Tipo e detalhe da linha do período de vigência.

        Com motivo, o tipo diz o motivo ("Período de substituição por
        férias"); sem ele, é a inserção de data de vigência.

        Args:
            versao: Versão com período informado.

        Returns:
            tuple: Tipo da alteração e período formatado.

        """
        assert versao.data_fim is not None
        periodo = (
            f"{_formatar_data(versao.data_inicio)} a "
            f"{_formatar_data(versao.data_fim)}"
        )
        if versao.motivo is None:
            return TIPO_INSERCAO_VIGENCIA, periodo
        descricao = versao.motivo.descricao.strip()
        descricao = descricao[:1].lower() + descricao[1:]
        return f"Período de substituição {descricao}", periodo

    @classmethod
    def historico(cls, remetente: Remetente) -> list[AlteracaoRemetente]:
        """Alterações feitas nos dados do remetente.

        Cada versão é comparada com os dados que valiam quando ela foi
        gravada (a versão anterior vigente naquele dia ou, sem ela, os
        dados do próprio remetente), que são os dados que a edição usou
        como base. Cada campo alterado vira uma linha; o período de
        vigência, quando informado, vira outra.

        Args:
            remetente: Remetente consultado.

        Returns:
            list: Alterações da mais recente para a mais antiga.

        """
        versoes = list(
            remetente.versoes.select_related("responsavel", "motivo").order_by(
                "criado_em", "id"
            )
        )

        por_versao: list[list[AlteracaoRemetente]] = []
        for indice, versao in enumerate(versoes):
            dia = timezone.localdate(versao.criado_em)
            anterior = next(
                (v for v in reversed(versoes[:indice]) if v.vale_em(dia)),
                remetente,
            ).dados()
            responsavel = _nome_do_responsavel(versao)

            linhas = [
                AlteracaoRemetente(
                    data_alteracao=versao.criado_em,
                    alteracao=TIPO_ALTERACAO_POR_CAMPO[campo],
                    detalhe=valor if campo in CAMPOS_COM_DETALHE else None,
                    responsavel=responsavel,
                )
                for campo, valor in versao.dados().items()
                if valor != anterior[campo]
            ]
            if versao.data_fim is not None:
                alteracao, detalhe = cls._alteracao_do_periodo(versao)
                linhas.append(
                    AlteracaoRemetente(
                        data_alteracao=versao.criado_em,
                        alteracao=alteracao,
                        detalhe=detalhe,
                        responsavel=responsavel,
                    )
                )
            por_versao.append(linhas)

        return [linha for linhas in reversed(por_versao) for linha in linhas]
