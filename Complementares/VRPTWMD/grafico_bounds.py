# Gráfico de LB e UB ao longo do tempo, lidos das linhas "global bounds" do log do BaPCod.
# Uso: python grafico_bounds.py <saida.pdf> <log1> [<log2> ...]   (um painel por log; funciona com o log ainda em andamento)
import re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PADRAO = re.compile(r"global bounds : \[\s*(\S+)\s*,\s*(\S+)\s*\], TIME = .*?= (\d+)")
UB_COR, LB_COR, TINTA, TINTA2, GRADE = "#2a78d6", "#eb6834", "#1f1f1e", "#5f5e58", "#e4e3de"


def le(log):
    t, lb, ub = [], [], []
    for l in open(log, encoding="utf-8", errors="replace"):
        m = PADRAO.search(l)
        if m and float(m[1]) > 0:                      # antes da 1ª raiz o LB vale -1e12
            t.append(int(m[3]) / 100 / 3600); lb.append(float(m[1])); ub.append(float(m[2]))
    fim = "Search is finished" in open(log, encoding="utf-8", errors="replace").read()
    return t, lb, ub, fim


def painel(ax, log):
    t, lb, ub, fim = le(log)
    nome = re.search(r"(C\d+_n\d+_m\d+)", log)[1]
    ax.step(t, ub, where="post", color=UB_COR, lw=2, label="UB (melhor solução)")
    ax.step(t, lb, where="post", color=LB_COR, lw=2, label="LB (limitante inferior)")
    gap = (ub[-1] - lb[-1]) / ub[-1] * 100
    rotulos = ((ub[-1], f"UB {ub[-1]:,.0f}", UB_COR, "bottom"), (lb[-1], f"LB {lb[-1]:,.0f}", LB_COR, "top"))
    if gap < 1e-6:                                      # fechou: um rótulo só
        rotulos = ((ub[-1], f"ótimo {ub[-1]:,.0f}", TINTA, "bottom"),)
    for y, txt, cor, va in rotulos:
        ax.plot(t[-1], y, "o", ms=5, color=cor, mec="white", mew=1.5, zorder=3)
        ax.annotate(txt.replace(",", "."), (t[-1], y), xytext=(-4, 4 if va == "bottom" else -4),
                    textcoords="offset points", ha="right", va=va, fontsize=8, color=TINTA)
    estado = "ótimo provado" if fim and gap < 1e-6 else ("terminou" if fim else "em andamento")
    ax.set_title(f"{nome}: {estado}, gap {gap:.2f}% em {t[-1]:.1f} h".replace(".", ","), fontsize=9, color=TINTA, loc="left")
    ax.set_xlabel("tempo (h)", fontsize=8, color=TINTA2)
    ax.set_xlim(0, max(t[-1] * 1.02, 0.1))
    ax.grid(axis="y", color=GRADE, lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TINTA2)
    ax.tick_params(labelsize=7, colors=TINTA2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    return len(t)


if __name__ == "__main__":
    saida, logs = sys.argv[1], sys.argv[2:]
    fig, axs = plt.subplots(1, len(logs), figsize=(4.6 * len(logs), 2.9), squeeze=False)
    for ax, log in zip(axs[0], logs):
        n = painel(ax, log)
        assert n > 0, f"{log}: nenhuma linha 'global bounds'"   # ponytail: checagem mínima do parser
    axs[0][0].legend(fontsize=7, frameon=False, loc="center left")
    fig.tight_layout()
    fig.savefig(saida)
    print(f"{saida}: {len(logs)} painel(is)")
