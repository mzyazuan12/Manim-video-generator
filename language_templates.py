from manim import config
from manim.utils.tex_templates import TexTemplate, TexTemplateLibrary

def get_template(lang: str):
    """Get appropriate TeX template for the given language."""
    if lang in ("zh", "zh_cn", "zh_tw"):
        config.tex_engine = "xelatex"
        return TexTemplateLibrary.ctex               # Chinese

    if lang in ("ja", "jp"):
        config.tex_engine = "xelatex"
        t = TexTemplate()
        t.add_to_preamble(r"""
\usepackage{xeCJK}
\setCJKmainfont{Noto Serif CJK JP}
""")
        return t                                     # Japanese

    if lang in ("ko", "kr"):
        config.tex_engine = "xelatex"
        t = TexTemplate()
        t.add_to_preamble(r"""
\usepackage{kotex}
""")
        return t                                     # Korean

    if lang == "ar":
        config.tex_engine = "xelatex"
        t = TexTemplate()
        t.add_to_preamble(r"""
\usepackage{arabicx}
\newfontfamily\arabicfont[Script=Arabic]{Amiri}
""")
        return t                                     # Arabic

    if lang == "hi":
        config.tex_engine = "xelatex"
        t = TexTemplate()
        t.add_to_preamble(r"""
\usepackage{fontspec}
\newfontfamily\devanagarifont{Noto Serif Devanagari}
\setmainfont{Noto Serif Devanagari}
""")
        return t                                     # Hindi

    # Fallback - keep default LaTeX
    return TexTemplateLibrary.default

def set_language(scene, lang_code="en"):
    """Set the language template for a scene."""
    tpl = get_template(lang_code)
    # overrides Scene-wide default
    scene.renderer.tex_template = tpl