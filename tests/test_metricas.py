import math

import pytest

from leis_ingestion.metricas import cobertura_at_k, ndcg_at_k, recall_at_k, reciprocal_rank

# --- recall_at_k ---------------------------------------------------------------


def test_recall():
    ranking = ["a", "b", "c"]
    relevantes = {"a", "c", "z"}

    assert recall_at_k(ranking, relevantes, k=2) == pytest.approx(1 / 3)
    assert recall_at_k(ranking, relevantes, k=3) == pytest.approx(2 / 3)


def test_recall_k_maior_que_o_ranking():
    assert recall_at_k(["a"], {"a", "b"}, k=10) == pytest.approx(0.5)


def test_recall_sem_relevantes_e_erro():
    with pytest.raises(ValueError):
        recall_at_k(["a"], set(), k=10)


# --- reciprocal_rank -----------------------------------------------------------


def test_rr_primeiro_relevante_na_segunda_posicao():
    assert reciprocal_rank(["x", "a", "b"], {"a", "b"}) == pytest.approx(0.5)


def test_rr_primeira_posicao():
    assert reciprocal_rank(["a", "x"], {"a"}) == 1.0


def test_rr_nenhum_relevante():
    assert reciprocal_rank(["x", "y"], {"a"}) == 0.0


# --- ndcg_at_k (graus 0, 1, 2) -------------------------------------------------


def test_ndcg_ranking_perfeito():
    assert ndcg_at_k(["a", "b", "x"], {"a": 2, "b": 1}, k=3) == pytest.approx(1.0)


def test_ndcg_binario_relevante_fora_do_lugar():
    # Todos com grau 1 = caso binário.
    # DCG = 1/log2(2) + 1/log2(4) = 1.5 ; IDCG = 1/log2(2) + 1/log2(3)
    esperado = 1.5 / (1 + 1 / math.log2(3))

    assert ndcg_at_k(["a", "x", "b"], {"a": 1, "b": 1}, k=3) == pytest.approx(esperado)


def test_ndcg_graduado_inverte_os_graus():
    # O grau 1 veio antes do grau 2.
    # DCG  = 1/log2(2) + 2/log2(3)
    # IDCG = 2/log2(2) + 1/log2(3)
    esperado = (1 + 2 / math.log2(3)) / (2 + 1 / math.log2(3))

    assert ndcg_at_k(["b", "a"], {"a": 2, "b": 1}, k=2) == pytest.approx(esperado)


def test_ndcg_grau_2_no_topo_vale_mais_que_grau_1_no_topo():
    graus = {"a": 2, "b": 1}

    assert ndcg_at_k(["a", "x"], graus, k=2) > ndcg_at_k(["b", "x"], graus, k=2)


def test_ndcg_grau_zero_e_julgado_irrelevante():
    # "z" foi julgado e não é relevante: não ganha nada e não entra no ideal.
    assert ndcg_at_k(["z", "a"], {"a": 1, "z": 0}, k=2) == pytest.approx(1 / math.log2(3))


def test_ndcg_nenhum_relevante_no_topo():
    assert ndcg_at_k(["x", "y", "a"], {"a": 1}, k=2) == 0.0


def test_ndcg_ideal_limitado_a_k():
    # 3 relevantes, k=2: o ideal só tem 2 posições (os dois de maior grau).
    assert ndcg_at_k(["a", "b"], {"a": 2, "b": 2, "c": 1}, k=2) == pytest.approx(1.0)


def test_ndcg_sem_relevantes_e_erro():
    with pytest.raises(ValueError):
        ndcg_at_k(["a"], {}, k=10)
    with pytest.raises(ValueError):
        ndcg_at_k(["a"], {"a": 0}, k=10)


# --- cobertura_at_k ------------------------------------------------------------


def test_cobertura_conta_julgados_de_qualquer_grau():
    graus = {"a": 2, "b": 0}
    assert cobertura_at_k(["a", "x", "b", "y"], graus, k=4) == pytest.approx(0.5)


def test_cobertura_posicao_vazia_nao_conta():
    assert cobertura_at_k(["a"], {"a": 1}, k=10) == pytest.approx(0.1)
