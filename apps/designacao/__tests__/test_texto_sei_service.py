"""Testes para o TextoSeiService."""

import pytest
from rest_framework.exceptions import ValidationError

from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.designacao.services.texto_sei_service import (
    REMETENTE_PROVISORIO,
    TextoSeiService,
)
from apps.gestao.__tests__.factories import (
    criar_cargo_base,
    criar_modelo_portaria,
    criar_unidade,
)
from apps.gestao.models.modelo_portaria import ModeloPortaria
from apps.gestao.models.unidade import Unidade


@pytest.mark.django_db
def test_gerar_preview_substitui_variaveis_do_modelo():
    """Verifica que o texto final tem as variáveis substituídas."""
    modelo = criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        texto_portaria=(
            "Designa [[NOME_SERVIDOR]], RF [[NUMERO_RF]], para [[CARGO]]."
        ),
    )

    modelo_usado, texto = TextoSeiService.gerar_preview(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_ato_pai="",
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
        dados={
            "NOME_SERVIDOR": "Maria Antônia Herrera",
            "NUMERO_RF": "1234567",
            "CARGO": "Coordenador Pedagógico",
        },
    )

    assert modelo_usado == modelo
    assert texto == (
        "Designa Maria Antônia Herrera, RF 1234567, "
        "para Coordenador Pedagógico."
    )


@pytest.mark.django_db
def test_gerar_preview_substitui_placeholder_sem_dado_por_vazio():
    """Verifica que uma variável sem valor correspondente vira string vazia."""
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        texto_portaria="Cargo: [[CARGO]].",
    )

    _, texto = TextoSeiService.gerar_preview(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_ato_pai="",
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
        dados={},
    )

    assert texto == "Cargo: ."


@pytest.mark.django_db
def test_gerar_preview_resolve_modelo_por_tipo_ato_pai():
    """Verifica que apostilas de designação e de cessação usam modelos distintos."""  # noqa: E501
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.APOSTILA,
        tipo_ato_pai=AtoAdministrativo.Tipo.DESIGNACAO,
        texto_portaria="Apostila de designação.",
    )
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.APOSTILA,
        tipo_ato_pai=AtoAdministrativo.Tipo.CESSACAO,
        texto_portaria="Apostila de cessação.",
    )

    _, texto = TextoSeiService.gerar_preview(
        tipo_portaria=AtoAdministrativo.Tipo.APOSTILA,
        tipo_ato_pai=AtoAdministrativo.Tipo.CESSACAO,
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
        dados={},
    )

    assert texto == "Apostila de cessação."


@pytest.mark.django_db
def test_gerar_preview_resolve_modelo_por_tipo_cargo():
    """Verifica que designação de cargo vago e disponível usam modelos distintos."""  # noqa: E501
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
        texto_portaria="Designação para cargo vago.",
    )
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_DISPONIVEL,
        texto_portaria="Designação para cargo disponível.",
    )

    _, texto = TextoSeiService.gerar_preview(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_ato_pai="",
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_DISPONIVEL,
        dados={},
    )

    assert texto == "Designação para cargo disponível."


@pytest.mark.django_db
def test_gerar_preview_levanta_erro_sem_modelo_ativo():
    """Verifica que a ausência de modelo ativo gera erro de validação."""
    with pytest.raises(ValidationError):
        TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.CESSACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados={},
        )


@pytest.mark.django_db
def test_gerar_preview_levanta_erro_quando_tipo_cargo_nao_bate():
    """Verifica que um modelo cadastrado para outro tipo_cargo não é usado."""
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
    )

    with pytest.raises(ValidationError):
        TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_DISPONIVEL,
            dados={},
        )


@pytest.mark.django_db
def test_gerar_preview_ignora_modelo_inativo():
    """Verifica que um modelo inativo não é usado na geração do texto."""
    criar_modelo_portaria(
        tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
        status=ModeloPortaria.Status.INATIVO,
    )

    with pytest.raises(ValidationError):
        TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados={},
        )


@pytest.mark.django_db
class TestNomeOficialDaUnidade:
    """`UNIDADE_PROPONENTE` e `UNIDADE` vêm do cadastro de unidades."""

    @pytest.fixture(autouse=True)
    def modelo(self, db):
        return criar_modelo_portaria(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            texto_portaria=(
                "lotado(a) na [[UNIDADE]], para [[UNIDADE_PROPONENTE]]."
            ),
        )

    @pytest.fixture
    def unidades(self, db):
        criar_unidade(
            nome="EMEF Oficial Proponente",
            codigo_hierarquico="999900000010000",
            codigo_ue="999001",
        )
        criar_unidade(
            nome="EMEI Oficial Lotação",
            codigo_hierarquico="999900000020000",
            codigo_ue="999002X",
        )

    @staticmethod
    def _gerar(**codigos):
        _, texto = TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados={
                "UNIDADE": "EMEI Nome Eol",
                "UNIDADE_PROPONENTE": "EMEF Nome Eol",
            },
            **codigos,
        )
        return texto

    def test_troca_pelos_nomes_oficiais(self, unidades):
        texto = self._gerar(
            codigo_hierarquico="999900000010000",
            indicado_codigo_ue_lotacao="0999002",
        )

        assert texto == (
            "lotado(a) na EMEI Oficial Lotação, para EMEF Oficial Proponente."
        )

    def test_proponente_sem_eh_cadastrado_usa_codigo_ue(self, unidades):
        texto = self._gerar(codigo_hierarquico="999999999999999", ue="999001")

        assert texto.endswith("para EMEF Oficial Proponente.")

    def test_sem_codigos_mantem_dados_enviados(self, unidades):
        assert self._gerar() == (
            "lotado(a) na EMEI Nome Eol, para EMEF Nome Eol."
        )

    def test_codigo_fora_do_cadastro_mantem_dados_enviados(self, unidades):
        texto = self._gerar(
            codigo_hierarquico="999999999999999",
            indicado_codigo_ue_lotacao="999999",
        )

        assert texto == "lotado(a) na EMEI Nome Eol, para EMEF Nome Eol."

    def test_lotacao_pela_ue_do_cargo_base_com_sobreposto(self, unidades):
        criar_unidade(
            nome="EMEF Oficial Sobreposto",
            codigo_hierarquico="999900000030000",
            codigo_ue="999003",
        )

        texto = self._gerar(
            indicado_codigo_ue_cargo_base="999002",
            indicado_codigo_ue_lotacao="999003",
            indicado_possui_cargo_sobreposto=True,
        )

        assert texto.startswith("lotado(a) na EMEI Oficial Lotação,")

    def test_sobreposto_sem_ue_do_cargo_base_mantem_dados(self, unidades):
        texto = self._gerar(
            indicado_codigo_ue_lotacao="999002",
            indicado_possui_cargo_sobreposto=True,
        )

        assert texto.startswith("lotado(a) na EMEI Nome Eol,")


@pytest.mark.django_db
class TestVariaveisComArtigo:
    """`NA_UNIDADE` e `NA_UNIDADE_PROPONENTE`: nome com "na"/"no"."""

    @pytest.fixture(autouse=True)
    def modelo(self, db):
        return criar_modelo_portaria(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            texto_portaria=(
                "lotado(a) [[NA_UNIDADE]], [[NA_UNIDADE_PROPONENTE]]."
            ),
        )

    @staticmethod
    def _gerar(dados, **codigos):
        _, texto = TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados=dados,
            **codigos,
        )
        return texto

    def test_artigo_do_cadastro(self, db):
        criar_unidade(
            nome="CEMEI Oficial Proponente",
            codigo_hierarquico="999900000010000",
            codigo_ue="999001",
            artigo=Unidade.Artigo.A,
        )
        criar_unidade(
            nome="EMEI Oficial Lotação",
            codigo_hierarquico="999900000020000",
            codigo_ue="999002",
            artigo=Unidade.Artigo.O,
        )

        texto = self._gerar(
            {"UNIDADE": "Emei X", "UNIDADE_PROPONENTE": "Cemei Y"},
            codigo_hierarquico="999900000010000",
            indicado_codigo_ue_cargo_base="999002",
        )

        assert texto == (
            "lotado(a) no EMEI Oficial Lotação, na CEMEI Oficial Proponente."
        )

    def test_sem_cadastro_deduz_pelo_nome_enviado(self, db):
        texto = self._gerar(
            {"UNIDADE": "Cei Diret Jd X", "UNIDADE_PROPONENTE": "Emef Y"}
        )

        assert texto == "lotado(a) no Cei Diret Jd X, na Emef Y."

    def test_sem_nome_fica_vazio(self, db):
        assert self._gerar({}) == "lotado(a) , ."


@pytest.mark.django_db
class TestVariavelDre:
    """`DRE` vem da unidade proponente no cadastro de unidades."""

    @pytest.fixture(autouse=True)
    def modelo(self, db):
        return criar_modelo_portaria(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            texto_portaria="[[DRE]]",
        )

    @staticmethod
    def _gerar(**codigos):
        _, texto = TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados={"DRE": "DIRETORIA REGIONAL DE EDUCACAO BUTANTA"},
            **codigos,
        )
        return texto

    def test_dre_da_tabela_de_unidades(self, db):
        """Dados reais: CEI Jardim Primavera I (tabela da migration 0014)."""
        texto = self._gerar(codigo_hierarquico="162400000710000")

        assert texto == (
            "Diretoria Regional de Educação Freguesia / Brasilândia"
        )

    def test_unidade_fora_do_cadastro_mantem_dado_enviado(self, db):
        texto = self._gerar(codigo_hierarquico="999999999999999")

        assert texto == "DIRETORIA REGIONAL DE EDUCACAO BUTANTA"

    def test_variavel_disponivel_no_cadastro_do_modelo(self):
        assert ("DRE", "Diretoria Regional de Educação (DRE)") in (
            ModeloPortaria.variaveis_disponiveis()
        )


@pytest.mark.django_db
class TestDadosCalculados:
    """`EH`, `ANO_PORTARIA`, `PROVIMENTO` e `REMETENTE` vêm do backend."""

    @staticmethod
    def _gerar(texto_portaria, dados=None, **kwargs):
        criar_modelo_portaria(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            texto_portaria=texto_portaria,
        )
        _, texto = TextoSeiService.gerar_preview(
            tipo_portaria=AtoAdministrativo.Tipo.DESIGNACAO,
            tipo_ato_pai="",
            tipo_cargo=ModeloPortaria.TipoCargo.CARGO_VAGO,
            dados=dados or {},
            **kwargs,
        )
        return texto

    def test_eh_vem_do_codigo_hierarquico(self):
        texto = self._gerar(
            "EH [[EH]]", codigo_hierarquico=" 999900000010000 "
        )

        assert texto == "EH 999900000010000"

    def test_sem_codigo_hierarquico_mantem_eh_enviado(self):
        assert self._gerar("EH [[EH]]", {"EH": "123"}) == "EH 123"

    @pytest.mark.parametrize(
        ("portaria", "esperado"),
        [("1123/2026", "2026"), ("1123", ""), ("", "")],
    )
    def test_ano_da_portaria(self, portaria, esperado):
        texto = self._gerar("[[ANO_PORTARIA]]", {"PORTARIA": portaria})

        assert texto == esperado

    def test_ano_enviado_prevalece(self):
        texto = self._gerar(
            "[[ANO_PORTARIA]]",
            {"PORTARIA": "1123/2026", "ANO_PORTARIA": "2025"},
        )

        assert texto == "2025"

    def test_provimento_do_cargo_base_sem_ponto_final(self):
        criar_cargo_base(
            codigo_cargo="99379", provimento=" portando diploma de X. "
        )

        texto = self._gerar(
            "a partir de 01/01/2026, [[PROVIMENTO]].",
            codigo_cargo="099379",
        )

        assert texto == "a partir de 01/01/2026, portando diploma de X."

    def test_cargo_fora_do_cadastro_mantem_provimento_enviado(self):
        texto = self._gerar(
            "[[PROVIMENTO]]", {"PROVIMENTO": "enviado"}, codigo_cargo="1"
        )

        assert texto == "enviado"

    def test_remetente_provisorio(self):
        # TODO: ajustar quando existir o cadastro de remetentes.
        texto = self._gerar("[[REMETENTE]], no uso de suas atribuições")

        assert texto == f"{REMETENTE_PROVISORIO}, no uso de suas atribuições"
        assert REMETENTE_PROVISORIO == "ainda não implementado"
