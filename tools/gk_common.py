"""Compact authoring helper for the General Knowledge Kids pack.

Each topic spec becomes a full gen_common.T() record. Grade 1 uses the short
summary; grade 2 uses the fuller body written for 7-8 year olds.
"""
from gen_common import T


def G(id, title, summary, body, facts, vocab, qa, keywords, image,
      mins=2, difficulty=1, curiosity=""):
    """Build one topic. facts=[(title,text)], vocab=[(term,def)], qa=[(q,a,why)]."""
    return T(
        id, title, summary,
        g1=summary,
        g2=body,
        facts=[(t, x) for t, x in facts],
        vocab=[(t, d) for t, d in vocab],
        qa=[(q, a, e) for q, a, e in qa],
        keywords=keywords,
        mins=mins,
        difficulty=difficulty,
        image=image,
        curiosity=curiosity,
    )
