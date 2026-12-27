# Terminology resolution guide

The most common failure of machine paper translation is **literal terminology**.
This file explains how to resolve terms so the translation sounds like it was
written by a researcher in the field.

## Procedure

1. **Read enough context first.** Skim the abstract, intro, and the section where
   a term is *defined*. A term's correct rendering often only becomes clear from
   its definition (e.g. "localisation" is not "本地化" but "把信息局限到对应概念维度").
2. **Classify the term.**
   - *Established technical term* → use the standard rendering used in that
     community's Chinese literature (see table / your knowledge).
   - *Proper noun / dataset / method name* → keep the Latin name
     (`CUB`, `AwA2`, `CIFAR10`, `CEM`, `D-CRM`, `Hybrid CBM`); optionally add a
     Chinese gloss on first use.
   - *Author-year citation* → never translate; keep `(Koh et al., 2020)`.
   - *Abstract noun with a field-specific meaning* → resolve via definition, not
     by dictionary sense.
3. **Be consistent.** One term ⇒ one rendering throughout, recorded in the
   glossary. Homonyms handled separately.
4. **When unsure**, pick the best rendering and attach a `"note"`. Do not bury a
   guess in the body.

## Method / architecture / dataset names — do NOT translate

A named method, architecture, dataset or metric is a *proper name*: keep it in
English (optionally add a one-time Chinese gloss in parentheses, but the running
text uses the English name/acronym). Translating these is a common, ugly error.

| keep as-is | never write |
|---|---|
| Concept Bottleneck Model (CBM) / CBMs | 概念瓶颈模型 |
| Hybrid CBM / Hybrid CBMs | 混合概念瓶颈模型、混合 CBM |
| Concept Embedding Model (CEM) / CEMs | 概念嵌入模型 |
| IntCEM, IntCEMs | — |
| D-CRM | — |
| CUB, AwA2, CIFAR10 | — |
| ROC-AUC, top-1 | — |

Generic categories and technical vocabulary (concept-based models, concept
encoder, sufficiency, localisation, residual pathway, intervention harm, …) **are**
translated — see the reference glossary below and `glossary_example.json`
(`"keep": true` marks the names that must stay English; the checker enforces it).

## Reference glossary — ML / interpretability / concept-based models

| English | 中文 | gloss / caution |
|---|---|---|
| concept-based models (CMs) | 基于概念的模型 | keep the acronym (CMs) |
| Concept Bottleneck Model (CBM) | 概念瓶颈模型 | |
| Hybrid CBM | 混合概念瓶颈模型 | a CBM with a residual branch |
| Concept Embedding Model (CEM) | 概念嵌入模型 | |
| concept representation | 概念表示 | |
| concept encoder / task predictor | 概念编码器 / 任务预测器 | |
| concept intervention | 概念干预 | correcting a predicted concept to its true value |
| intervenability | 可干预性 | monotone accuracy gain as more concepts are corrected |
| intervention harm | 干预危害 | worsening of downstream prediction after intervention |
| endpoint (full) intervention harm | 终点（完全）干预危害 | harm after ALL concepts corrected |
| partial intervention harm | 部分干预危害 | harm along a partial correction path |
| benign leakage | 良性泄漏 | leakage that does not harm performance/intervenability |
| information leakage | 信息泄漏 | not 漏水/漏出 |
| sufficiency | 充分性 | I(Y;Z|C) ≈ I(Y;X|C) |
| sufficiency discrepancy | 充分性偏差 | |
| localisation | 局部化 | assigning info to the matching concept dimension; NOT 本地化 |
| localisation discrepancy | 局部化偏差 | |
| residual pathway / representation | 残差通路 / 残差表示 | |
| monotonic intervention (loss) | 单调干预（损失） | correcting an extra concept never raises risk |
| stop-gradient | 停止梯度 | |
| shortcut learning | 捷径学习 | |
| out-of-distribution (OOD) | 分布外 | |
| mutual information | 互信息 | |
| task risk / task loss | 任务风险 / 任务损失 | |
| harmful-path prevalence | 有害路径占比 | |
| intervention trajectory / edge | 干预轨迹 / 干预边 | |
| stratum / strata | 分层 | |
| concept supervision incompleteness | 概念监督不完整性 | |
| linear–Gaussian model | 线性—高斯模型 | |
| top-1 accuracy | top-1 准确率 | keep "top-1" |
| ROC-AUC | ROC-AUC | keep |
| two-sided t-test | 双侧 t 检验 | |

## Notation conventions used by this skill

Keep these inline tokens as written (the displayed equations are preserved as
original glyphs regardless):

- `L_int`, `L_mono`, `L_MI`, `ℓ_S`, `R_C`, `R_S`, `R_∅`, `η(S)`
- `Δ_S`, `Δ_(L,i)`, `ĉ`, `Ĉ`, `c_i`, `C_i`, `Ĉ_(−i)`, `Ω_pre^C`
- `λ_c`, `λ_int`, `λ_mono`, `ω`, `μ`, `ε`, `β`, `α`
- superscripts like `10⁻²⁸` may be written `10^-28` in the PDF layer (font
  coverage); DOCX/Markdown keep the Unicode form.

## Note (译注) conventions

- Attach a note only to genuinely ambiguous/abstract terms, at first definition.
- PDF: a red `*` marker plus a margin text annotation (does not disturb body).
- Markdown: an inline `<sup>〔译注：…〕</sup>` after the sentence.
- DOCX: an italic red `〔译注：…〕` run after the paragraph.
