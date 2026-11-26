"""UB do VRPTWMD-2R com o Hexaly, sobre os mesmos padrões do modelo VRPSolver (exporta_padroes.jl).

Decisões: a lista de parkings de cada veículo (partição) e o padrão de cada parking; o nº de entregadores
do veículo é o maior k (rotas a pé) entre os padrões da sua lista. Chegando ao parking i em s = max(saída anterior + d1, a_i), o padrão exige s <= L e o veículo
sai em max(s + Δ, E); a volta ao depósito tem de ser <= b0.
Objetivos (lexicográficos): 1) soma das violações (atraso sobre L, volta tardia); 2) custo.
A solução é conferida em Python puro (confere) antes de virar UB.

Uso:  python vrptwmd_hexaly.py <arquivo.dat> [segundos=600] [threads=8]
Saída: uma linha em ub_hexaly.csv (instancia,n,viavel,custo,segundos) e a solução em Instancias_m/hexaly/<nome>.sol
"""
import os, sys, time
import hexaly.optimizer as hx

FV, CV, FD, CD = 1000, 10, 100, 1
AQUI = os.path.dirname(os.path.abspath(__file__))


def le(path):
    t = [l.split() for l in open(path) if l.strip()]
    n, K, Q, b0 = map(int, t[0])
    a, b, q = (list(map(int, t[r])) for r in (1, 2, 3))
    d1 = [list(map(int, t[4 + i])) for i in range(n + 1)]
    U = [tuple(map(int, l)) for l in t[6 + n:6 + n + int(t[5 + n][0])]]   # (i, k, dist, Δ, E, L)
    pads = [[u for u in U if u[0] == i + 1] for i in range(n)]
    return dict(n=n, K=K, Q=Q, b0=b0, a=a, b=b, q=q, d1=d1, pads=pads)


def confere(D, rotas, escolha):
    """Custo da solução, recalculado sem o Hexaly; levanta AssertionError se ela for inviável."""
    n, d1, pads = D["n"], D["d1"], D["pads"]
    assert sorted(i for r in rotas for i in r) == list(range(n)), "cada parking uma vez"
    assert sum(1 for r in rotas if r) <= D["K"], "frota"
    custo = CD * sum(pads[i][escolha[i]][2] for i in range(n))
    for r in filter(None, rotas):
        assert sum(D["q"][i] for i in r) <= D["Q"], "capacidade"
        t, prev, dv = 0, 0, 0
        for i in r:
            _, k, _, Δ, E, L = pads[i][escolha[i]]
            s = max(t + d1[prev][i + 1], D["a"][i])
            assert s <= L <= D["b"][i], f"chegada {s} ao parking {i + 1} depois de L = {L}"
            t, dv, prev = max(s + Δ, E), dv + d1[prev][i + 1], i + 1
        assert t + d1[prev][0] <= D["b0"], "volta ao depósito"
        l = max(pads[i][escolha[i]][1] for i in r)             # menor equipe que atende os padrões escolhidos
        custo += FV + FD * l + CV * (dv + d1[prev][0])
    return custo


def resolve(D, segundos, threads):
    n, K, pads = D["n"], D["K"], D["pads"]
    with hx.HexalyOptimizer() as opt:
        m = opt.model
        seqs = [m.list(n) for _ in range(K)]
        m.constraint(m.partition(seqs))
        pat = [m.int(0, len(p) - 1) for p in pads]
        patA = m.array(pat)
        mx = max(len(p) for p in pads)                         # ponytail: tabelas completadas com o último padrão (o int não chega lá)
        col = lambda c: m.array([[p[min(h, len(p) - 1)][c] for h in range(mx)] for p in pads])
        kA, distA, DA, EA, LA = (col(c) for c in (1, 2, 3, 4, 5))
        at = lambda A, x: A[x][patA[x]]
        aA, qA = m.array(D["a"]), m.array(D["q"])
        d1 = D["d1"]
        dC = m.array([[d1[i + 1][j + 1] for j in range(n)] for i in range(n)])
        d0 = m.array([d1[0][i + 1] for i in range(n)])
        dV = m.array([d1[i + 1][0] for i in range(n)])

        viol, custo = [], [CD * m.sum(at(distA, i) for i in range(n))]
        for s in seqs:
            c = m.count(s)
            l = m.max(m.range(0, c), m.lambda_function(lambda j: at(kA, s[j])))   # menor equipe que atende a rota
            chega = lambda j, ant: m.max(m.iif(j == 0, d0[s[j]], ant + dC[s[j - 1]][s[j]]), aA[s[j]])
            sai = m.array(m.range(0, c), m.lambda_function(
                lambda j, prev: m.max(chega(j, prev) + at(DA, s[j]), at(EA, s[j]))))
            viol.append(m.sum(m.range(0, c), m.lambda_function(
                lambda j: m.max(0, chega(j, sai[j - 1]) - at(LA, s[j])))))
            viol.append(m.iif(c > 0, m.max(0, sai[c - 1] + dV[s[c - 1]] - D["b0"]), 0))
            m.constraint(m.sum(m.range(0, c), m.lambda_function(lambda j: qA[s[j]])) <= D["Q"])
            dv = m.iif(c > 0, d0[s[0]] + m.sum(m.range(1, c), m.lambda_function(lambda j: dC[s[j - 1]][s[j]]))
                       + dV[s[c - 1]], 0)
            custo.append(m.iif(c > 0, FV + FD * l, 0) + CV * dv)
        m.minimize(m.sum(viol))
        m.minimize(m.sum(custo))
        m.close()
        opt.param.time_limit = segundos
        opt.param.nb_threads = threads
        opt.param.verbosity = 0
        opt.solve()
        if opt.solution.status in (hx.HxSolutionStatus.INCONSISTENT, hx.HxSolutionStatus.INFEASIBLE):
            return None
        return [list(s.value) for s in seqs], [p.value for p in pat]


if __name__ == "__main__":
    arq = sys.argv[1]
    segundos = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    D = le(arq)
    nome = os.path.splitext(os.path.basename(arq))[0]
    t0 = time.time()
    sol = resolve(D, segundos, threads)
    seg = round(time.time() - t0, 1)
    try:
        assert sol is not None, "Hexaly sem solução"
        rotas, escolha = sol
        custo, viavel = confere(D, rotas, escolha), 1
    except AssertionError as e:
        custo, viavel = "", 0
        print(f"{nome}: inviável ({e})")
    with open(os.path.join(AQUI, "ub_hexaly.csv"), "a") as f:
        f.write(f"{nome},{D['n']},{viavel},{custo},{seg}\n")
    if viavel:
        os.makedirs(os.path.join(AQUI, "Instancias_m", "hexaly"), exist_ok=True)
        with open(os.path.join(AQUI, "Instancias_m", "hexaly", nome + ".sol"), "w", encoding="utf-8") as f:
            f.write(f"custo {custo}\n")
            for r in filter(None, rotas):
                l = max(D["pads"][i][escolha[i]][1] for i in r)
                f.write(f"veículo com {l} entregador(es): " + " -> ".join(
                    f"P{i + 1}(dist={D['pads'][i][escolha[i]][2]}, k={D['pads'][i][escolha[i]][1]})" for i in r) + "\n")
        print(f"{nome}: custo {custo} (conferido) em {seg} s")
