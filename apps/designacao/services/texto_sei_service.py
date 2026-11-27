"""Serviço de geração do texto SEI a partir de modelos de portaria.

Resolve o modelo de portaria vigente para um tipo de ato e monta o
texto final substituindo as variáveis do modelo pelos dados recebidos.
Não persiste nada — a persistência do texto gerado é responsabilidade
do fluxo de criação/apostilamento de cada ato.
"""

import re

from rest_framework.exceptions import ValidationError

from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.modelo_portaria import ModeloPortaria
from apps.gestao.services.modelo_portaria_service import (
    ModeloPortariaService,
)
from apps.gestao.services.unidade_service import (
    UnidadesOficiais,
    codigo_ue_cargo_base_indicado,
    na_unidade,
)

_PLACEHOLDER = re.compile(r"\[\[(\w+)\]\]")

# TO-DO: trocar pelo remetente do cadastro de remetentes (tela "Gestão de
# remetentes" no front), que ainda não foi implementado.
REMETENTE_PROVISORIO = "ainda não implementado"


class TextoSeiService:
    """Gera a prévia do texto SEI de um ato a partir do modelo vigente."""

    @staticmethod
    def gerar_preview(
        tipo_portaria: str,
        tipo_ato_pai: str,
        tipo_cargo: str,
        dados: dict[str, str],
        codigo_hierarquico: str = "",
        ue: str = "",
        indicado_codigo_ue_cargo_base: str = "",
        indicado_codigo_ue_lotacao: str = "",
        indicado_possui_cargo_sobreposto: bool = False,
        codigo_cargo: str = "",
    ) -> tuple[ModeloPortaria, str]:
        """Resolve o modelo vigente e monta o texto final.

        `UNIDADE_PROPONENTE`, `UNIDADE` e `DRE` recebem o nome oficial do
        cadastro de unidades quando o código da unidade é informado e
        está cadastrado; caso contrário, fica o valor enviado em `dados`.
        `EH`, `ANO_PORTARIA`, `PROVIMENTO` e `REMETENTE` também são
        preenchidos aqui (ver `_com_dados_calculados`).

        Args:
            tipo_portaria: Tipo do ato para o qual o texto está sendo
                gerado (designação, cessação, apostila ou
                insubsistência).
            tipo_ato_pai: Tipo do ato pai, quando aplicável.
            tipo_cargo: Se o cargo do ato é vago ou disponível —
                designação e cessação têm textos diferentes para
                cada caso.
            dados: Dicionário de variáveis (mesmas chaves de
                `ModeloPortaria.Variavel`) já resolvidas pelo
                requisitante, para substituição no texto do modelo.
            codigo_hierarquico: EH da unidade proponente.
            ue: Código EOL da unidade proponente, usado quando o EH não
                está no cadastro.
            indicado_codigo_ue_cargo_base: Código EOL da UE do cargo
                base do indicado, cujo nome é a `UNIDADE`.
            indicado_codigo_ue_lotacao: Código EOL da UE de lotação do
                indicado; usado para a `UNIDADE` só sem cargo sobreposto
                e sem `indicado_codigo_ue_cargo_base`.
            indicado_possui_cargo_sobreposto: Se o indicado tem cargo
                sobreposto.
            codigo_cargo: Código EOL do cargo a ser ocupado, para o
                `PROVIMENTO` do cadastro de cargos base.

        Returns:
            tuple[ModeloPortaria, str]: Modelo usado e texto já
            renderizado.

        Raises:
            ValidationError: Quando não há modelo ativo para a
            combinação de tipos informada.

        """
        modelo = ModeloPortariaService.resolver_ativo(
            tipo_portaria, tipo_ato_pai, tipo_cargo
        )
        if modelo is None:
            raise ValidationError(
                {
                    "modelo_portaria": (
                        "Não há modelo de portaria ativo cadastrado "
                        "para este tipo de ato."
                    )
                }
            )

        dados = TextoSeiService._com_nomes_oficiais(
            dados,
            codigo_hierarquico,
            ue,
            codigo_ue_cargo_base_indicado(
                indicado_codigo_ue_cargo_base,
                indicado_codigo_ue_lotacao,
                indicado_possui_cargo_sobreposto,
            ),
        )
        dados = TextoSeiService._com_dados_calculados(
            dados, codigo_hierarquico, codigo_cargo
        )
        texto = TextoSeiService._renderizar(modelo.texto_portaria, dados)
        return modelo, texto

    @staticmethod
    def _com_dados_calculados(
        dados: dict[str, str], codigo_hierarquico: str, codigo_cargo: str
    ) -> dict[str, str]:
        """Preenche `EH`, `ANO_PORTARIA`, `PROVIMENTO` e `REMETENTE`.

        - `EH`: o código hierárquico da unidade proponente.
        - `ANO_PORTARIA`: o ano de `PORTARIA` ("1123/2026" → "2026"),
          quando não vem em `dados`.
        - `PROVIMENTO`: o do cargo a ser ocupado no cadastro de cargos
          base, como na lauda.
        - `REMETENTE`: provisório, até existir o cadastro de remetentes.

        Sem como calcular, fica o valor enviado em `dados`.

        Returns:
            dict[str, str]: Cópia de `dados` com os valores preenchidos.

        """
        var = ModeloPortaria.Variavel
        dados = dict(dados)
        if codigo_hierarquico and codigo_hierarquico.strip():
            dados[var.EH] = codigo_hierarquico.strip()
        portaria = (dados.get(var.PORTARIA) or "").strip()
        if not dados.get(var.ANO_PORTARIA) and "/" in portaria:
            dados[var.ANO_PORTARIA] = portaria.rsplit("/", 1)[1].strip()
        provimento = _provimento(codigo_cargo)
        if provimento:
            dados[var.PROVIMENTO] = provimento
        # TO-DO: preencher com o cadastro de remetentes quando existir.
        if not dados.get(var.REMETENTE):
            dados[var.REMETENTE] = REMETENTE_PROVISORIO
        return dados

    @staticmethod
    def _com_nomes_oficiais(
        dados: dict[str, str],
        codigo_hierarquico: str,
        ue: str,
        codigo_ue_cargo_base: str,
    ) -> dict[str, str]:
        """Troca o nome das unidades e da DRE pelo oficial e monta ``NA_*``.

        A `DRE` é a da unidade proponente no cadastro de unidades. Sem
        cadastro, fica o valor enviado em `dados`.

        `NA_UNIDADE` e `NA_UNIDADE_PROPONENTE` são o nome precedido de
        "na"/"no", com o artigo do cadastro de unidades.

        Mesma busca da lauda: a proponente pelo EH (ou pelo código da UE,
        sem cadastro para o EH) e a lotação do indicado pelo código da UE
        do cargo base.

        Returns:
            dict[str, str]: Cópia de `dados` com os nomes trocados.

        """
        unidades = UnidadesOficiais.carregar(
            ehs=[codigo_hierarquico],
            codigos_ue=[ue, codigo_ue_cargo_base],
        )
        var = ModeloPortaria.Variavel
        dados = dict(dados)
        proponente = unidades.pelo_eh_ou_codigo_ue(codigo_hierarquico, ue)
        if proponente is not None:
            dados[var.UNIDADE_PROPONENTE] = proponente.nome
            # Nome completo e acentuado ("Diretoria Regional de Educação
            # Butantã"); unidades da SME trazem "Secretaria Municipal de
            # Educação".
            dados[var.DRE] = proponente.dre
        lotacao = unidades.pelo_codigo_ue(codigo_ue_cargo_base)
        if lotacao is not None:
            dados[var.UNIDADE] = lotacao.nome
        # Sempre preenchidas pelo backend, mesmo sem cadastro: aí o
        # artigo é deduzido do nome enviado em `dados`.
        dados[var.NA_UNIDADE_PROPONENTE] = na_unidade(
            dados.get(var.UNIDADE_PROPONENTE) or "", proponente
        )
        dados[var.NA_UNIDADE] = na_unidade(
            dados.get(var.UNIDADE) or "", lotacao
        )
        return dados

    @staticmethod
    def _renderizar(texto_portaria: str, dados: dict[str, str]) -> str:
        """Substitui as variáveis `[[CHAVE]]` do texto pelos dados.

        Args:
            texto_portaria: Texto do modelo, com placeholders no
                formato `[[CHAVE]]`.
            dados: Valores a substituir, indexados pela mesma chave
                usada no placeholder. Placeholders sem valor
                correspondente são substituídos por string vazia.

        Returns:
            str: Texto com todas as variáveis substituídas.

        """

        def _substituir(match: re.Match[str]) -> str:
            chave = match.group(1)
            valor = dados.get(chave, "")
            return str(valor) if valor is not None else ""

        return _PLACEHOLDER.sub(_substituir, texto_portaria)


def _provimento(codigo_cargo: str) -> str:
    """Provimento do cargo base, sem o ponto final; vazio sem cadastro.

    O ponto sai porque o modelo continua a frase depois da variável.
    """
    codigo = (codigo_cargo or "").strip().lstrip("0")
    if not codigo:
        return ""
    cargo = CargoBase.objects.filter(codigo_cargo=codigo).first()
    if cargo is None:
        return ""
    return cargo.provimento.strip().rstrip(".")
