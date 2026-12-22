class UDError(Exception):
    pass


def _no_incluido(*_, **__):
    raise NotImplementedError("La evaluación de modelos no está incluida en la aplicación")


load_conllu = load_conllu_file = evaluate = build_evaluation_table = _no_incluido
