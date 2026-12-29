"""Testes dos relatórios de designação e de cessação de cargo."""

import datetime
import secrets

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.designacao.__tests__.factories import (
    criar_ato_cessacao,
    criar_ato_designacao,
)
from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.designacao.models.designacao import ImpedimentoSubstituicao
from apps.gestao.__tests__.factories import criar_cargo_base
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.unidade import Unidade

User = get_user_model()

URL_DESIGNACOES = reverse("designacao:relatorio-designacoes")
URL_CESSACOES = reverse("designacao:relatorio-cessacoes")
URL_CARGOS = reverse("designacao:relatorio-cargos")

PUBLICADO = AtoAdministrativo.StatusPublicacao.PUBLICADO
NAO_PUBLICADO = AtoAdministrativo.StatusPublicacao.NAO_PUBLICADO


@pytest.fixture
def auth_client(db):
    """Cliente autenticado para as requisições dos testes."""
    password = secrets.token_urlsafe(16)
    user = User.objects.create_user(username="test", password=password)
    client = APIClient()
    client.credentials(
        HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}"
    )
    return client


def _designacao(status=NAO_PUBLICADO, **kwargs):
    """Cria uma designação com a situação de publicação informada."""
    ato = criar_ato_designacao(**kwargs)
    if status != NAO_PUBLICADO:
        AtoAdministrativo.objects.filter(pk=ato.pk).update(
            status_publicacao=status
        )
    return ato


def _ids(resposta):
    """Ids das linhas do relatório."""
    return {linha["id"] for linha in resposta.data}


def _unidade(codigo_hierarquico, tipo_ue, codigo_ue=""):
    """Cria uma unidade no cadastro da Gestão."""
    return Unidade.objects.create(
        nome=f"Unidade {codigo_hierarquico}",
        codigo_hierarquico=codigo_hierarquico,
        dre="DRE Teste",
        tipo_ue=tipo_ue,
        codigo_ue=codigo_ue,
        artigo=Unidade.Artigo.A,
    )


# ── Acesso e validação ───────────────────────────────────────────────────────


@pytest.mark.django_db
@pytest.mark.parametrize("url", [URL_DESIGNACOES, URL_CESSACOES])
def test_exige_autenticacao(url):
    """Sem token, o relatório não é gerado."""
    assert APIClient().get(url, {"dre": "1"}).status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize(
    "parametros",
    [{}, {"dre": ""}, {"dre": ","}, {"nome_titular": "   "}, {"x": "1"}],
)
@pytest.mark.parametrize("url", [URL_DESIGNACOES, URL_CESSACOES])
def test_exige_ao_menos_um_filtro(auth_client, url, parametros):
    """Sem nenhum filtro preenchido a API responde 400."""
    _designacao()

    resposta = auth_client.get(url, parametros)

    assert resposta.status_code == 400
    assert resposta.data["detail"] == (
        "Informe ao menos um filtro para gerar o relatório."
    )


@pytest.mark.django_db
def test_situacao_doc_invalida_responde_400(auth_client):
    """Opção fora da lista da situação do DOC é recusada."""
    resposta = auth_client.get(URL_DESIGNACOES, {"situacao_doc": "XPTO"})

    assert resposta.status_code == 400
    assert "situacao_doc" in resposta.data


@pytest.mark.django_db
def test_sem_resultado_devolve_lista_vazia(auth_client):
    """Filtro que não casa com nada devolve lista vazia."""
    _designacao(dre="108100")

    resposta = auth_client.get(URL_DESIGNACOES, {"dre": "999999"})

    assert resposta.status_code == 200
    assert resposta.data == []


# ── Linha do relatório de designações ───────────────────────────────────────


@pytest.mark.django_db
def test_linha_da_designacao_traz_as_colunas_do_relatorio(auth_client):
    """A linha traz as colunas obrigatórias e as opcionais."""
    CargoBase.objects.get_or_create(
        codigo_cargo="9998",
        defaults={
            "descricao_resumida": "Cargo do relatório",
            "descricao_completa": "CARGO DE TESTE DO RELATÓRIO",
            "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
            "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
        },
    )
    impedimento = ImpedimentoSubstituicao.objects.create(
        codigo="LIC_MED_REL", descricao="Licença médica"
    )
    _unidade("EH-1", "EMEF")
    ato = _designacao(
        status=PUBLICADO,
        dre="108100",
        dre_nome="DRE Butantã",
        unidade_proponente="EMEF BRASIL-JAPÃO",
        codigo_hierarquico="EH-1",
        ue="019453",
        indicado_nome_civil="Tatiane Cristina Marques",
        indicado_rf="1234567",
        titular_nome_servidor="José Victor Ferreira",
        titular_rf="7654321",
        cargo_vaga=9998,
        impedimento_substituicao=impedimento,
        data_inicio=datetime.date(2026, 2, 1),
        data_fim=datetime.date(2026, 6, 30),
        numero_portaria=12,
        ano_vigente="2026",
        sei_numero="6016.2026/0000001-1",
        doc=datetime.date(2026, 2, 5),
    )

    resposta = auth_client.get(URL_DESIGNACOES, {"dre": "108100"})

    assert resposta.status_code == 200
    assert resposta.data == [
        {
            "id": ato.pk,
            "dre": "DRE Butantã",
            "tipo_unidade": "EMEF",
            "unidade_educacional": "EMEF BRASIL-JAPÃO",
            "codigo_ue": "019453",
            "nome_substituto": "Tatiane Cristina Marques",
            "rf_substituto": "1234567",
            "nome_titular": "José Victor Ferreira",
            "rf_titular": "7654321",
            "cargo_codigo": 9998,
            "cargo": "CARGO DE TESTE DO RELATÓRIO",
            "doc": "2026-02-05",
            "situacao_doc": "PUBLICADO",
            "situacao_doc_display": "Publicado",
            "numero_portaria": 12,
            "ano_portaria": "2026",
            "numero_sei": "6016.2026/0000001-1",
            "data_inicio": "2026-02-01",
            "data_fim": "2026-06-30",
            "tipo_impedimento": "Licença médica",
            "provimento_cargo": None,
        }
    ]


@pytest.mark.django_db
def test_nome_usa_o_nome_de_servidor_sem_nome_civil(auth_client):
    """Sem nome civil, a coluna de nome usa o nome de servidor."""
    _designacao(
        dre="1", indicado_nome_civil="", indicado_nome_servidor="Servidor"
    )

    linha = auth_client.get(URL_DESIGNACOES, {"dre": "1"}).data[0]

    assert linha["nome_substituto"] == "Servidor"
    assert linha["tipo_unidade"] == ""
    assert linha["cargo"] is None
    assert linha["tipo_impedimento"] is None
    assert linha["data_fim"] is None


@pytest.mark.django_db
def test_insubsistente_e_outros_tipos_ficam_fora(auth_client):
    """Só designações válidas entram no relatório de designações."""
    valida = _designacao(dre="1")
    insubsistente = _designacao(dre="1")
    AtoAdministrativo.objects.filter(pk=insubsistente.pk).update(ativo=False)
    criar_ato_cessacao(valida)

    assert _ids(auth_client.get(URL_DESIGNACOES, {"dre": "1"})) == {valida.pk}


@pytest.mark.django_db
def test_ordena_por_dre_unidade_e_substituto(auth_client):
    """Linhas ordenadas por DRE, unidade e nome do substituto."""
    c = _designacao(dre="1", dre_nome="DRE B", unidade_proponente="A")
    b = _designacao(
        dre="1",
        dre_nome="DRE A",
        unidade_proponente="B",
        indicado_nome_servidor="Zé",
    )
    a = _designacao(
        dre="1",
        dre_nome="DRE A",
        unidade_proponente="B",
        indicado_nome_servidor="Ana",
    )

    resposta = auth_client.get(URL_DESIGNACOES, {"dre": "1"})

    assert [linha["id"] for linha in resposta.data] == [a.pk, b.pk, c.pk]


# ── Combinação dos filtros ──────────────────────────────────────────────────


@pytest.mark.django_db
def test_dentro_do_filtro_vale_qualquer_opcao(auth_client):
    """Vários valores no mesmo filtro: registros de qualquer um deles."""
    bt = _designacao(dre="108100")
    cl = _designacao(dre="108200")
    _designacao(dre="108300")

    resposta = auth_client.get(URL_DESIGNACOES, {"dre": "108100,108200"})

    assert _ids(resposta) == {bt.pk, cl.pk}


@pytest.mark.django_db
def test_entre_filtros_todos_precisam_ser_atendidos(auth_client):
    """Filtros diferentes: o registro precisa atender a todos."""
    alvo = _designacao(dre="108100", cargo_vaga=3379)
    _designacao(dre="108100", cargo_vaga=3360)
    _designacao(dre="108200", cargo_vaga=3379)

    resposta = auth_client.get(
        URL_DESIGNACOES, {"dre": "108100", "cargo": "3379,3352"}
    )

    assert _ids(resposta) == {alvo.pk}


@pytest.mark.django_db
def test_filtros_de_texto(auth_client):
    """Nome por trecho (servidor ou civil), RF exato e SEI por trecho."""
    alvo = _designacao(
        indicado_nome_civil="Tatiane Cristina",
        indicado_rf="1111111",
        titular_nome_civil="José Victor",
        titular_rf="2222222",
        sei_numero="6016.2026/0000123-4",
    )
    _designacao(indicado_rf="11111112")

    for parametros in [
        {"nome_substituto": "cristina"},
        {"rf_substituto": "1111111"},
        {"nome_titular": " victor "},
        {"rf_titular": "2222222"},
        {"numero_sei": "0000123"},
    ]:
        resposta = auth_client.get(URL_DESIGNACOES, parametros)
        assert _ids(resposta) == {alvo.pk}, parametros


@pytest.mark.django_db
def test_filtros_de_portaria_e_impedimento(auth_client):
    """Número e ano da portaria e tipo de impedimento."""
    licenca = ImpedimentoSubstituicao.objects.create(
        codigo="LIC_REL", descricao="Licença"
    )
    ferias = ImpedimentoSubstituicao.objects.create(
        codigo="FER_REL", descricao="Férias"
    )
    a = _designacao(
        numero_portaria=10,
        ano_vigente="2026",
        impedimento_substituicao=licenca,
    )
    b = _designacao(
        numero_portaria=11, ano_vigente="2025", impedimento_substituicao=ferias
    )
    _designacao(numero_portaria=12, ano_vigente="2024")

    assert _ids(auth_client.get(URL_DESIGNACOES, {"numero_portaria": 10})) == {
        a.pk
    }
    assert _ids(
        auth_client.get(URL_DESIGNACOES, {"ano_portaria": "2026,2025"})
    ) == {a.pk, b.pk}
    assert _ids(
        auth_client.get(
            URL_DESIGNACOES, {"tipo_impedimento": f"{licenca.pk},{ferias.pk}"}
        )
    ) == {a.pk, b.pk}


@pytest.mark.django_db
def test_ue_aceita_codigo_com_ou_sem_zeros(auth_client):
    """O código da UE casa com ou sem zeros à esquerda."""
    a = _designacao(ue="019453")
    b = _designacao(ue="94765")
    _designacao(ue="000001")

    resposta = auth_client.get(URL_DESIGNACOES, {"ue": "19453,094765"})

    assert _ids(resposta) == {a.pk, b.pk}


@pytest.mark.django_db
def test_tipo_unidade_pelo_eh_e_pelo_codigo_ue(auth_client):
    """Tipo da unidade vem do cadastro, pelo EH ou pelo código da UE."""
    _unidade("EH-CEI", "CEI DIRET")
    _unidade("EH-OUTRO", "CEI INDIR", codigo_ue="94765X")
    _unidade("EH-EMEF", "EMEF", codigo_ue="094765")
    pelo_eh = _designacao(codigo_hierarquico="EH-CEI")
    pelo_codigo = _designacao(codigo_hierarquico="SEM-CADASTRO", ue="94765")
    _designacao(codigo_hierarquico="SEM-CADASTRO", ue="1")

    resposta = auth_client.get(
        URL_DESIGNACOES, {"tipo_unidade": "CEI DIRET,EMEF"}
    )

    assert _ids(resposta) == {pelo_eh.pk, pelo_codigo.pk}
    tipos = {linha["id"]: linha["tipo_unidade"] for linha in resposta.data}
    assert tipos == {pelo_eh.pk: "CEI DIRET", pelo_codigo.pk: "EMEF"}


@pytest.mark.django_db
def test_situacao_doc(auth_client):
    """Publicado, aguardando publicação ou os dois."""
    publicado = _designacao(status=PUBLICADO)
    aguardando = _designacao()

    def ids(valor):
        return _ids(auth_client.get(URL_DESIGNACOES, {"situacao_doc": valor}))

    assert ids("PUBLICADO") == {publicado.pk}
    assert ids("NAO_PUBLICADO") == {aguardando.pk}
    assert ids("PUBLICADO,NAO_PUBLICADO") == {publicado.pk, aguardando.pk}


# ── Período da designação ───────────────────────────────────────────────────


@pytest.fixture
def designacoes_publicadas():
    """Designações publicadas em períodos diferentes."""
    return {
        "jan": _designacao(
            status=PUBLICADO,
            data_inicio=datetime.date(2026, 1, 1),
            data_fim=datetime.date(2026, 1, 31),
        ),
        "mar": _designacao(
            status=PUBLICADO,
            data_inicio=datetime.date(2026, 3, 1),
            data_fim=datetime.date(2026, 3, 31),
        ),
        "sem_fim": _designacao(
            status=PUBLICADO, data_inicio=datetime.date(2025, 6, 1)
        ),
        "sem_fim_fev": _designacao(
            status=PUBLICADO, data_inicio=datetime.date(2026, 2, 10)
        ),
    }


@pytest.mark.django_db
def test_periodo_fechado_traz_designacoes_de_periodo_fechado_no_intervalo(
    auth_client, designacoes_publicadas
):
    """Datas inicial e final: designações com término contidas no período."""
    resposta = auth_client.get(
        URL_DESIGNACOES,
        {
            "situacao_doc": "PUBLICADO",
            "periodo_inicio": "2026-01-01",
            "periodo_fim": "2026-02-28",
        },
    )

    assert _ids(resposta) == {designacoes_publicadas["jan"].pk}


@pytest.mark.django_db
def test_periodo_fechado_exclui_designacao_que_so_cruza_o_intervalo(
    auth_client, designacoes_publicadas
):
    """Designação que começa antes do período não entra."""
    resposta = auth_client.get(
        URL_DESIGNACOES,
        {"periodo_inicio": "2026-01-15", "periodo_fim": "2026-03-31"},
    )

    assert _ids(resposta) == {designacoes_publicadas["mar"].pk}


@pytest.mark.django_db
def test_so_data_inicial_traz_designacoes_ate_ulterior_deliberacao(
    auth_client, designacoes_publicadas
):
    """Só a data inicial: designações sem término iniciadas a partir dela."""
    resposta = auth_client.get(
        URL_DESIGNACOES, {"periodo_inicio": "2026-01-01"}
    )

    assert _ids(resposta) == {designacoes_publicadas["sem_fim_fev"].pk}


@pytest.mark.django_db
def test_so_data_final(auth_client, designacoes_publicadas):
    """Só a data final: designações de período fechado encerradas até ela."""
    resposta = auth_client.get(URL_DESIGNACOES, {"periodo_fim": "2026-02-28"})

    assert _ids(resposta) == {designacoes_publicadas["jan"].pk}


@pytest.mark.django_db
def test_periodo_nao_restringe_os_que_aguardam_publicacao(
    auth_client, designacoes_publicadas
):
    """Com Publicado + Aguardando, o período vale só para os publicados."""
    aguardando = _designacao(data_inicio=datetime.date(2020, 1, 1))

    resposta = auth_client.get(
        URL_DESIGNACOES,
        {
            "situacao_doc": "PUBLICADO,NAO_PUBLICADO",
            "periodo_inicio": "2026-03-01",
            "periodo_fim": "2026-03-31",
        },
    )

    assert _ids(resposta) == {designacoes_publicadas["mar"].pk, aguardando.pk}


@pytest.mark.django_db
def test_data_final_anterior_a_inicial_responde_400(auth_client):
    """A data final não pode ser anterior à data inicial."""
    resposta = auth_client.get(
        URL_DESIGNACOES,
        {"periodo_inicio": "2026-03-01", "periodo_fim": "2026-02-28"},
    )

    assert resposta.status_code == 400
    assert "periodo_fim" in resposta.data


@pytest.mark.django_db
def test_periodo_invalido_responde_400(auth_client):
    """Data em formato inválido é recusada."""
    resposta = auth_client.get(URL_DESIGNACOES, {"periodo_inicio": "31/12"})

    assert resposta.status_code == 400
    assert "periodo_inicio" in resposta.data


# ── Cargos do filtro ────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_cargos_exige_autenticacao():
    """Sem token, os cargos não são listados."""
    assert APIClient().get(URL_CARGOS).status_code == 401


@pytest.mark.django_db
def test_cargos_traz_ativos_e_inativos_usados_em_designacoes(auth_client):
    """Inativos vêm com ``ativo`` falso; extintos e não usados ficam fora."""
    criar_cargo_base(
        codigo_cargo="99001",
        descricao_completa="Diretor de Escola",
        descricao_resumida="Diretor",
    )
    criar_cargo_base(
        codigo_cargo="99002",
        descricao_completa="Coordenador de CEU",
        descricao_resumida="Coordenador de CEU",
        status=CargoBase.Status.INATIVO,
    )
    criar_cargo_base(
        codigo_cargo="99003",
        descricao_completa="Cargo extinto",
        descricao_resumida="Extinto",
        status=CargoBase.Status.EXTINTO,
    )
    criar_cargo_base(
        codigo_cargo="99004",
        descricao_completa="Fora da designação",
        descricao_resumida="Fora",
        utilizado_para_designacoes=False,
    )

    resposta = auth_client.get(URL_CARGOS)

    assert resposta.status_code == 200
    # O banco de teste já traz cargos base das migrações: confere só os criados.
    criados = [
        cargo for cargo in resposta.data if cargo["codigoCargo"] >= 99001
    ]
    assert criados == [
        {
            "codigoCargo": 99002,
            "nomeCargo": "Coordenador de CEU",
            "ativo": False,
        },
        {
            "codigoCargo": 99001,
            "nomeCargo": "Diretor de Escola",
            "ativo": True,
        },
    ]


# ── Relatório de cessações ──────────────────────────────────────────────────


@pytest.mark.django_db
def test_linha_da_cessacao_usa_os_dados_da_designacao_cessada(auth_client):
    """Unidade, servidores e período vêm da designação cessada.

    DOC, portaria e SEI são os da própria cessação.
    """
    designacao = _designacao(
        dre="108100",
        dre_nome="DRE Butantã",
        unidade_proponente="EMEF BRASIL-JAPÃO",
        indicado_nome_civil="Tatiane",
        titular_nome_civil="José",
        data_inicio=datetime.date(2026, 1, 1),
        numero_portaria=1,
    )
    cessacao = criar_ato_cessacao(
        designacao,
        numero_portaria=50,
        ano_vigente="2026",
        sei_numero="SEI-CESS",
        doc=datetime.date(2026, 4, 2),
        remocao=True,
        data_cessacao=datetime.date(2026, 4, 1),
    )

    resposta = auth_client.get(URL_CESSACOES, {"dre": "108100"})

    assert resposta.status_code == 200
    assert len(resposta.data) == 1
    linha = resposta.data[0]
    assert linha["id"] == cessacao.pk
    assert linha["designacao_id"] == designacao.pk
    assert linha["dre"] == "DRE Butantã"
    assert linha["unidade_educacional"] == "EMEF BRASIL-JAPÃO"
    assert linha["nome_substituto"] == "Tatiane"
    assert linha["nome_titular"] == "José"
    assert linha["data_inicio"] == "2026-01-01"
    assert linha["numero_portaria"] == 50
    assert linha["numero_sei"] == "SEI-CESS"
    assert linha["doc"] == "2026-04-02"
    assert linha["data_cessacao"] == "2026-04-01"
    assert linha["remocao"] is True


@pytest.mark.django_db
def test_relatorio_de_cessacoes_so_traz_cessacoes_validas(auth_client):
    """Designações e cessações insubsistentes ficam fora."""
    valida = criar_ato_cessacao(_designacao(dre="1"))
    insubsistente = criar_ato_cessacao(_designacao(dre="1"))
    AtoAdministrativo.objects.filter(pk=insubsistente.pk).update(ativo=False)

    assert _ids(auth_client.get(URL_CESSACOES, {"dre": "1"})) == {valida.pk}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("valor", "esperados"),
    [
        ("MARCADOS", {"remocao"}),
        ("NAO_MARCADOS", {"outro"}),
        ("MARCADOS,NAO_MARCADOS", {"remocao", "outro"}),
    ],
)
def test_cessacao_por_remocao(auth_client, valor, esperados):
    """Marcados, não marcados ou os dois."""
    cessacoes = {
        "remocao": criar_ato_cessacao(_designacao(), remocao=True),
        "outro": criar_ato_cessacao(_designacao(), remocao=False),
    }

    resposta = auth_client.get(URL_CESSACOES, {"cessacao_por_remocao": valor})

    assert resposta.status_code == 200
    assert _ids(resposta) == {cessacoes[nome].pk for nome in esperados}


@pytest.mark.django_db
def test_cessacao_por_remocao_nao_existe_no_relatorio_de_designacoes(
    auth_client,
):
    """O filtro de remoção é só do relatório de cessações."""
    resposta = auth_client.get(
        URL_DESIGNACOES, {"cessacao_por_remocao": "MARCADOS"}
    )

    assert resposta.status_code == 400


@pytest.mark.django_db
def test_filtros_da_cessacao_leem_a_designacao_e_o_proprio_ato(auth_client):
    """Unidade, cargo e período pela designação; DOC e SEI pela cessação."""
    _unidade("EH-CEI", "CEI DIRET")
    alvo = criar_ato_cessacao(
        _designacao(
            status=PUBLICADO,
            codigo_hierarquico="EH-CEI",
            ue="019453",
            cargo_vaga=3379,
            data_inicio=datetime.date(2026, 1, 1),
            data_fim=datetime.date(2026, 12, 31),
            sei_numero="SEI-DESIG",
        ),
        sei_numero="SEI-CESS",
    )
    AtoAdministrativo.objects.filter(pk=alvo.pk).update(
        status_publicacao=PUBLICADO
    )
    criar_ato_cessacao(_designacao(ue="1", cargo_vaga=3360))

    for parametros in [
        {"tipo_unidade": "CEI DIRET"},
        {"ue": "19453"},
        {"cargo": "3379"},
        {"numero_sei": "SEI-CESS"},
        {"situacao_doc": "PUBLICADO"},
        {
            "situacao_doc": "PUBLICADO",
            "periodo_inicio": "2026-01-01",
            "periodo_fim": "2026-12-31",
        },
    ]:
        resposta = auth_client.get(URL_CESSACOES, parametros)
        assert _ids(resposta) == {alvo.pk}, parametros

    resposta = auth_client.get(URL_CESSACOES, {"numero_sei": "SEI-DESIG"})
    assert resposta.data == []


# ── Consulta via POST (filtros no corpo) ────────────────────────────────────


@pytest.mark.django_db
def test_post_aceita_os_filtros_no_corpo(auth_client):
    """Listas separadas por vírgula ou como lista JSON dão o mesmo resultado."""
    a = _designacao(ue="019453")
    b = _designacao(ue="94765")
    _designacao(ue="000001")

    por_virgula = auth_client.post(
        URL_DESIGNACOES, {"ue": "19453,094765"}, format="json"
    )
    por_lista = auth_client.post(
        URL_DESIGNACOES, {"ue": ["19453", "094765"]}, format="json"
    )

    assert por_virgula.status_code == 200
    assert _ids(por_virgula) == _ids(por_lista) == {a.pk, b.pk}


@pytest.mark.django_db
def test_post_aceita_lista_grande_de_unidades(auth_client):
    """Milhares de códigos de UE, que estourariam a URL do GET."""
    alvo = _designacao(ue="019453")
    codigos = [f"{codigo:06d}" for codigo in range(200000, 205000)]

    resposta = auth_client.post(
        URL_DESIGNACOES,
        {"ue": ",".join([*codigos, "019453"]), "situacao_doc": None},
        format="json",
    )

    assert resposta.status_code == 200
    assert _ids(resposta) == {alvo.pk}


@pytest.mark.django_db
@pytest.mark.parametrize("url", [URL_DESIGNACOES, URL_CESSACOES])
def test_post_exige_ao_menos_um_filtro(auth_client, url):
    """Corpo sem filtro preenchido responde 400, como no GET."""
    resposta = auth_client.post(url, {"dre": ""}, format="json")

    assert resposta.status_code == 400
    assert resposta.data["detail"] == (
        "Informe ao menos um filtro para gerar o relatório."
    )


@pytest.mark.django_db
def test_post_recusa_corpo_que_nao_e_objeto(auth_client):
    """Corpo JSON que não é um objeto responde 400."""
    resposta = auth_client.post(URL_DESIGNACOES, ["dre"], format="json")

    assert resposta.status_code == 400
    assert "detail" in resposta.data


@pytest.mark.django_db
def test_post_da_cessacao_aplica_os_filtros(auth_client):
    """A consulta de cessações via POST usa os mesmos filtros do GET."""
    alvo = criar_ato_cessacao(_designacao(ue="019453"))
    criar_ato_cessacao(_designacao(ue="000001"))

    resposta = auth_client.post(
        URL_CESSACOES, {"ue": ["19453"]}, format="json"
    )

    assert resposta.status_code == 200
    assert _ids(resposta) == {alvo.pk}
