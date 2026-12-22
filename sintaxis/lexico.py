"""Información léxica mínima que Universal Dependencies no da: clases de verbos y partículas.

Todas las listas contienen lemas. Ampliarlas es la forma más simple de afinar los análisis.
"""

INACUSATIVOS = {
    "es": {"llegar", "venir", "ir", "caer", "morir", "nacer", "aparecer", "desaparecer", "salir", "entrar",
           "crecer", "ocurrir", "suceder", "pasar", "existir", "faltar", "quedar", "gustar", "encantar",
           "doler", "interesar", "importar", "volver", "regresar", "subir", "bajar", "haber", "sobrar", "surgir", "estar", "permanecer"},
    "en": {"arrive", "come", "go", "fall", "die", "appear", "disappear", "happen", "occur", "exist", "emerge",
           "arise", "leave", "return", "remain", "rise", "vanish", "be"},
    "ru": {"прийти", "приходить", "приехать", "приезжать", "идти", "пойти", "ехать", "поехать", "упасть", "падать",
           "умереть", "умирать", "родиться", "появиться", "появляться", "исчезнуть", "исчезать", "случиться",
           "произойти", "происходить", "уйти", "уходить", "уехать", "вернуться", "возвращаться", "существовать",
           "нравиться", "понравиться", "расти", "вырасти", "наступить", "болеть", "опоздать", "остаться", "быть", "войти", "выйти"},
}
# Verbos de ascenso: el sujeto superficial nace en la subordinada.
ASCENSO = {
    "es": {"parecer", "resultar", "soler", "acabar", "ir", "empezar", "comenzar", "dejar", "volver", "seguir", "continuar"},
    "en": {"seem", "appear", "tend", "happen", "begin", "start", "continue", "become", "remain", "stay", "look",
           "sound", "feel", "keep", "turn", "get"},
    "ru": {"казаться", "оказаться", "начать", "начинать", "стать", "становиться", "продолжать", "перестать",
           "оставаться", "остаться", "являться"},
}
# Marcado excepcional de caso: el objeto superficial es el sujeto de la subordinada.
MEC = {
    "es": {"hacer", "dejar", "ver", "oír", "considerar", "creer"},
    "en": {"want", "expect", "believe", "consider", "let", "make", "see", "hear", "watch", "find", "need", "help",
           "like", "prefer", "call"},
    "ru": {"считать", "видеть", "слышать"},
}
# Verbos con control de sujeto aunque tengan objeto (promise).
CONTROL_SUJETO = {"prometer", "promise", "обещать", "пообещать", "amenazar"}
METEOROLOGICOS = {"llover", "nevar", "tronar", "granizar", "amanecer", "anochecer", "haber",
                  "rain", "snow", "светать", "темнеть", "вечереть", "холодать"}

CLIMA = {"calor", "frío", "viento", "sol", "fresco", "bochorno"}      # «hace calor»

CLITICOS_ES = {"me", "te", "se", "lo", "la", "los", "las", "le", "les", "nos", "os"}
NEGACION = {"es": {"no"}, "en": {"not", "n't", "n’t"}, "ru": {"не"}}

# Auxiliares generados directamente en T. El resto nace en su proyección (Perf, Prog, Pas, Mod) y asciende.
AUX_EN_T = {"will", "would", "can", "could", "may", "might", "shall", "should", "must", "do"}

# Preposiciones que con verbos de movimiento o transferencia introducen argumentos.
P_META = {"es": {"a", "hacia", "hasta"}, "en": {"to", "into", "onto"}, "ru": {"в", "на", "к", "ко", "во"}}
VERBOS_META = {
    "es": {"ir", "venir", "llegar", "volver", "regresar", "viajar", "entrar", "subir", "bajar", "dar", "enviar",
           "mandar", "regalar", "decir", "entregar", "mostrar", "enseñar", "prestar", "llevar", "traer", "poner",
           "contar", "explicar", "escribir", "vender", "ofrecer", "pedir", "gustar", "encantar"},
    "en": {"go", "come", "return", "travel", "move", "give", "send", "show", "tell", "say", "hand", "lend", "bring",
           "take", "talk", "speak", "write", "listen", "explain", "sell", "offer", "walk", "run", "fly", "belong"},
    "ru": {"идти", "пойти", "ехать", "поехать", "прийти", "приехать", "вернуться", "войти", "ходить", "ездить",
           "положить", "поставить", "отправить", "уехать", "улететь", "лететь", "бежать", "приходить"},
}
CUANT_TOTAL = {"todo", "ambos", "all", "both", "half", "such", "весь", "оба"}

WH = {
    "es": {"qué", "quién", "quiénes", "cuál", "cuáles", "cuándo", "cuánto", "cuánta", "cuántos", "cuántas",
           "dónde", "adónde", "cómo"},
    "en": {"what", "who", "whom", "whose", "which", "when", "where", "why", "how"},
    "ru": {"что", "кто", "какой", "какая", "какое", "какие", "какую", "какого", "когда", "где", "куда", "откуда",
           "почему", "зачем", "как", "сколько", "чей", "чья", "чьё", "чьи", "кого", "кому", "кем", "чего", "чему",
           "чем", "ком", "чём", "скольких", "скольким", "сколькими"},
}
REL = {
    "es": {"que", "quien", "quienes", "cual", "cuales", "cuyo", "cuya", "cuyos", "cuyas", "donde", "cuando", "como"},
    "en": {"that", "who", "whom", "whose", "which", "when", "where", "why"},
    "ru": {"который", "кто", "что", "где", "куда", "когда", "чей", "откуда"},
}
# Verbos de reestructuración: admiten subida de clíticos («lo quiero comprar») y extracción de la subordinada.
REESTRUCTURACION = {"querer", "poder", "deber", "intentar", "saber", "ir", "acabar", "empezar", "comenzar", "soler", "pensar",
                    "tratar", "volver", "lograr", "conseguir", "desear", "esperar", "want", "try", "need", "plan", "hope",
                    "хотеть", "мочь", "пытаться", "начать", "решить", "попробовать"}
