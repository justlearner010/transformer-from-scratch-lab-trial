"""Micro-lab 1: implement the score matrix, not an elementwise product."""
import numpy as np


def score_probe(query: np.ndarray, key: np.ndarray) -> np.ndarray:
    """Return Q @ K.T; reject non-2D inputs and mismatched feature dimensions."""
    q_dim = query.ndim
    k_dim = key.ndim

    if q_dim != 2 or k_dim != 2:
        raise ValueError("不是2D的Q、K矩阵,不在运算范围")
    
    q_col = query.shape[1]
    k_row = key.shape[0]

    if q_col != k_row :
        raise ValueError("不满足矩阵运行条件")
    K_T = key.T
    res = query@K_T

    return res
    
    raise NotImplementedError("完成 score probe：解释为什么必须是 K.T")
