"""Micro-lab 0: complete one attention shape chain yourself."""


def complete_shape_chain(
    token_shape: tuple[int, int],
    query_weight_shape: tuple[int, int],
    key_weight_shape: tuple[int, int],
    value_weight_shape: tuple[int, int],
) -> dict[str, tuple[int, int]]:
    """Return Q, K, V, scores, weights, and output shapes; reject invalid Q/K."""
    l,d_model = token_shape
    d_mq = query_weight_shape[0]
    d_mk = key_weight_shape[0]
    d_mv = value_weight_shape[0]

    d_q = query_weight_shape[1]
    d_k = key_weight_shape[1]
    d_v = value_weight_shape[1]

    if d_model != d_mq:
        raise ValueError("W_Q的输入维度不是 token的d_model,不可乘")
    if d_model != d_mk:
        raise ValueError("W_K的输入维度不是 token的d_model,不可乘")
    if d_model != d_mv:
        raise ValueError("W_V的输入维度不是 token的d_model,不可乘")
    
    if not d_v:
        raise ValueError("这个权重不是二维矩阵不能计算")
    query_shape = (l,d_q)
    key_shape = (l,d_k)
    value_shape = (l,d_v)

    if d_q != d_k:
        raise ValueError("Q和K的最后一维不同，Q@K.T不成立")
    key_T_shape = (d_k,l)

    score = (l,l)

    output_shape = (score[0],value_shape[1])

    d = {
        "Q":query_shape,
        "K":key_shape,
        "V":value_shape,
        "scores":score,
        "weights": ,
        "output shapes":output_shape
    }

    raise NotImplementedError("完成 shape trace：先写预测，再让每一步 shape 闭合")
