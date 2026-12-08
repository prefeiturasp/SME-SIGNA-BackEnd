"""Factories de teste para o app gestao."""

from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.modelo_portaria import ModeloPortaria
from apps.gestao.models.unidade import Unidade


def criar_cargo_base(**kwargs) -> CargoBase:
    """Cria um cargo base com valores padrão para uso em testes."""
    defaults = {
        "codigo_cargo": "9360",
        "descricao_completa": "DIRETOR DE ESCOLA MUNICIPAL",
        "descricao_eol": "DIRETOR DE ESCOLA MUNICIPAL",
        "descricao_resumida": "Diretor de Escola",
        "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
        "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
        "status": CargoBase.Status.ATIVO,
    }
    defaults.update(kwargs)
    return CargoBase.objects.create(**defaults)


def payload_modulo(**kwargs) -> dict:
    """Retorna um módulo do cargo válido no formato da API."""
    modulo = {
        "turmas": [
            {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            {"valor_inicial": 11, "valor_final": 20, "valor_modulo": 3},
        ],
        "tipos_unidade_educacional": [
            {"tipos_ue": ["EMEF", "EMEI"], "valor_modulo": 2},
        ],
    }
    modulo.update(kwargs)
    return modulo


def criar_modelo_portaria(**kwargs) -> ModeloPortaria:
    """Cria um modelo de portaria com valores padrão para uso em testes."""
    defaults = {
        "tipo_portaria": AtoAdministrativo.Tipo.DESIGNACAO,
        "status": ModeloPortaria.Status.ATIVO,
        "nome_modelo": "Designação diretor de escola",
        "tipo_cargo": ModeloPortaria.TipoCargo.CARGO_VAGO,
        "variaveis": [
            ModeloPortaria.Variavel.NOME_SERVIDOR,
            ModeloPortaria.Variavel.NUMERO_RF,
        ],
        "observacoes": "",
        "texto_portaria": "O Secretário Municipal de Educação designa...",
    }
    defaults.update(kwargs)
    return ModeloPortaria.objects.create(**defaults)


def criar_unidade(**kwargs) -> Unidade:
    """Cria uma unidade com valores padrão para uso em testes.

    Os códigos padrão não existem na tabela populada pela migration 0014.
    """
    defaults = {
        "nome": "EMEF Professora Unidade de Teste",
        "codigo_hierarquico": "999900000010000",
        "dre": "Diretoria Regional de Educação Butantã",
        "tipo_ue": "EMEF",
        "codigo_ue": "999001",
        "artigo": Unidade.Artigo.A,
    }
    defaults.update(kwargs)
    return Unidade.objects.create(**defaults)
