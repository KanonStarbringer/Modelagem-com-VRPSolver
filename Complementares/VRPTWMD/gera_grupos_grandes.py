"""Gera instâncias VRPTWMD-2R com m clientes em cada grupo, a partir das instâncias de Senna et al. (2024).

Os parkings são os primeiros clientes da instância Solomon original (como em Senna: os 25 parkings de
<base>_25_125 são os clientes 1..25 do Solomon); o gerador fica com os N primeiros que comportam m clientes. A leva 1
procura só entre os 25 parkings de Senna; a leva 2, entre os 100 clientes do Solomon.
Depósito e capacidade vêm do Solomon; a frota é max(K, N), o que garante a solução de um veículo por grupo.
Deslocamentos e folgas são sorteados de <base>_25_125. Os clientes de cada grupo são trocados por m novos,
seguindo as regras observadas nos 11 310 clientes do benchmark:
  - abertura do cliente = abertura do parking;
  - fechamento = fechamento do parking + uma folga sorteada entre as folgas da própria instância base,
    alargado só quando preciso para que 3 entregadores consigam atender o grupo (ver gera);
  - posição = parking + um deslocamento (dx, dy) sorteado entre os da própria instância base;
  - demanda do parking repartida ao acaso entre os m clientes (no mínimo 1 cada);
  - tempo de serviço igual ao da base.
Um parking "comporta m" se a escala construída em gera (3 rotas a pé) volta ao depósito antes de ele fechar.
Nos horizontes curtos (R1 e RC1: depósito fecha em 230 e 240) muitos parkings não comportam; se nem os 100
bastam, a instância sai com menos de N grupos. A semente não depende de N: a instância com mais grupos começa
pelos mesmos grupos da menor (mesmos base e m).

Uso:  python gera_grupos_grandes.py
  leva 1 (N = 10, m em MS)      -> Instancias_m/<base>_m<m>.txt
  levas 2 e 3 (N em NS, m em MS2) -> Instancias_m/<base>_n<N>_m<m>.txt
"""
import os, random

AQUI = os.path.dirname(os.path.abspath(__file__))
BASES = ["C101", "C104", "R101", "R104", "RC101", "RC104"]   # janelas apertadas (1) e folgadas (4) das 3 classes
MS = [8, 9, 10, 12, 15]
N = 10                                                        # grupos por instância na leva 1: isola o efeito de m
NS, MS2 = [25, 50, 75, 100], [10, 12]                         # leva 2 (25, 50) e leva 3 (75, 100): mais grupos, para estressar o VRPSolver
VEL = 3                                                       # entregador a 1/3 da velocidade do veículo


def le(path):
    L = [l.split() for l in open(path) if l.strip()]
    ik = next(i for i, l in enumerate(L) if l[0] == "CLU")
    ic = next(i for i, l in enumerate(L) if l[0] == "CUST")
    K, Q = map(int, L[ik - 1])
    clu = [list(map(int, l)) for l in L[ik + 1:ic]]
    cus = [list(map(int, l)) for l in L[ic + 1:]]
    return K, Q, clu, cus


def reparte(q, m, rng):                                       # q em m partes inteiras >= 1
    cortes = sorted(rng.sample(range(1, q), m - 1))
    return [b - a for a, b in zip([0] + cortes, cortes + [q])]


def dt(u, v):                                                 # distância truncada, como no parser
    return int(((u[1] - v[1]) ** 2 + (u[2] - v[2]) ** 2) ** 0.5)


def le_solomon(base):
    L = [l.split() for l in open(os.path.join(AQUI, "..", "VRPTW", "Instancias", f"{base}.txt")) if l.strip()]
    i = next(i for i, l in enumerate(L) if l[0] == "CUST")
    return [list(map(int, l)) for l in L[i + 1:]]


def gera(base, m, N=N, ate=25, seed=0):   # ate: candidatos a parking (25 = os de Senna; 100 = Solomon todo)
    K, Q, clu, cus = le(os.path.join(AQUI, "Instancias", "Solomon_25_125", f"{base}_25_125.txt"))   # deslocamentos e folgas
    solomon = le_solomon(base)
    assert solomon[:len(clu)] == clu                           # os parkings de Senna são os primeiros clientes do Solomon
    rng = random.Random(f"{base}-{m}-{seed}")
    desl = [(c[1] - clu[c[7]][1], c[2] - clu[c[7]][2]) for c in cus]
    folga = [c[5] - clu[c[7]][5] for c in cus]
    serv = cus[0][6]
    dep, park, novos = clu[0], [], []
    for p in solomon[1:ate + 1]:
        if len(park) == N:
            break
        p = p[:]
        p[0], p[3] = len(park) + 1, max(p[3], m)              # ponytail: só sobe a demanda se q_i < m (cada cliente >= 1)
        cs = []
        for d in reparte(p[3], m, rng):
            dx, dy = rng.choice(desl)
            cs.append([0, p[1] + dx, p[2] + dy, d, p[4], min(p[5] + rng.choice(folga), dep[5]), serv, p[0]])
        # Escala que garante um padrão viável: 3 rotas a pé (clientes por fechamento, em rodízio) saindo na chegada
        # mais cedo do veículo; o fechamento de quem a escala atrasaria passa a ser o início do seu serviço.
        s0 = max(p[4], dt(dep, p))
        fim, ordem = s0, sorted(cs, key=lambda c: c[5])       # ordem fixa antes de alargar: cada cliente numa rota só
        for r in range(3):
            t, prev = s0, p
            for c in ordem[r::3]:
                t = max(t + VEL * dt(prev, c), c[4])
                c[5] = max(c[5], t)
                t, prev = t + serv, c
            fim = max(fim, t + VEL * dt(prev, p))
        if fim + dt(p, dep) > dep[5]:
            continue                                          # o parking não comporta m clientes
        park.append(p)
        for c in cs:
            c[0] = len(novos)
            novos.append(c)
    assert all(c[4] <= c[5] <= dep[5] for c in novos)
    assert all(sum(c[3] for c in novos if c[7] == p[0]) == p[3] for p in park)
    nome = f"{base}_m{m}" if N == 10 else f"{base}_n{N}_m{m}"
    K = max(K, len(park))
    linhas = [nome, "", f"{len(park)}\t{len(novos)}", "", "VEHICLE", "NUMBER     CAPACITY", f"  {K}         {Q}", "",
              "CLU NO.  XCOORD.   YCOORD.    DEMAND   READY TIME  DUE DATE   SERVICE   TIME"]
    linhas += ["".join(f"{v:>7}" for v in c) for c in [dep] + park]
    linhas += ["", "CUST NO.  XCOORD.   YCOORD.    DEMAND   READY TIME  DUE DATE   SERVICE TIME  CLUSTER"]
    linhas += ["".join(f"{v:>7}" for v in c) for c in novos]
    return nome, len(park), "\n".join(linhas) + "\n"


if __name__ == "__main__":
    saida = os.path.join(AQUI, "Instancias_m")                # fora de Instancias/: o auto-teste do parser lê todas as pastas de lá
    os.makedirs(saida, exist_ok=True)
    levas = [(N, m, 25) for m in MS] + [(n_, m, 100) for n_ in NS for m in MS2]
    total, anterior = 0, {}                                   # (base, m) -> (nome, n) da instância de 100 candidatos anterior
    for base in BASES:
        for n_, m, ate in levas:
            nome, n, txt = gera(base, m, n_, ate)
            arq = os.path.join(saida, nome + ".txt")
            if ate == 100 and anterior.get((base, m), ("", -1))[1] == n:   # acabaram os parkings: seria uma cópia
                print(f"{nome}: igual a {anterior[(base, m)][0]} ({n} grupos), não gerada")
                if os.path.exists(arq):
                    os.remove(arq)
                continue
            if ate == 100:
                anterior[(base, m)] = (nome, n)
            open(arq, "w").write(txt)
            total += 1
            if n < n_:
                print(f"{nome}: só {n} parkings comportam {m} clientes")
    # auto-teste: determinístico e com m clientes por grupo
    assert gera("C101", 8) == gera("C101", 8)
    _, _, clu, cus = le(os.path.join(saida, "R104_m12.txt"))
    assert all(sum(c[7] == i for c in cus) == 12 for i in range(1, len(clu)))
    _, _, c25, _ = le(os.path.join(saida, "C104_n25_m10.txt"))   # a de 25 grupos começa pelos grupos da de 10 (C104: todos comportam)
    _, _, c10, _ = le(os.path.join(saida, "C104_m10.txt"))
    assert c25[1:len(c10)] == c10[1:]
    print(f"OK: {total} instâncias em {saida}")
