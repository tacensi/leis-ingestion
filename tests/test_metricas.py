import math

import pytest

from leis_ingestion.metricas import ndcg_at_k, recall_at_k, reciprocal_rank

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


# --- ndcg_at_k -----------------------------------------------------------------


def test_ndcg_ranking_perfeito():
    assert ndcg_at_k(["a", "b", "x"], {"a", "b"}, k=3) == pytest.approx(1.0)


def test_ndcg_relevante_fora_do_lugar():
    # DCG = 1/log2(2) + 1/log2(4) = 1.5 ; IDCG = 1/log2(2) + 1/log2(3)
    esperado = 1.5 / (1 + 1 / math.log2(3))

    assert ndcg_at_k(["a", "x", "b"], {"a", "b"}, k=3) == pytest.approx(esperado)


def test_ndcg_nenhum_relevante_no_topo():
    assert ndcg_at_k(["x", "y", "a"], {"a"}, k=2) == 0.0


def test_ndcg_ideal_limitado_a_k():
    # 3 relevantes, k=2: o ideal só tem 2 posições.
    assert ndcg_at_k(["a", "b"], {"a", "b", "c"}, k=2) == pytest.approx(1.0)


def test_ndcg_sem_relevantes_e_erro():
    with pytest.raises(ValueError):
        ndcg_at_k(["a"], set(), k=10)
