# ============================================================
#  Parser do VRPTWMD-2R (Senna, Coelho, Morabito e Munari, EJOR 2024) + geração de padrões
# ============================================================
# Formato (Instances_Paper/README.md do site do Munari):
#   nome; "nº de clusters  nº de clientes"; VEHICLE / NUMBER CAPACITY / K Q
#   CLU NO.  X Y DEMANDA ABERTURA FECHAMENTO SERVIÇO           (linha 0 = depósito; demais = parkings)
#   CUST NO. X Y DEMANDA ABERTURA FECHAMENTO SERVIÇO CLUSTER   (clientes numerados a partir de 0)
# Distância euclidiana truncada + Floyd–Warshall em cada nível: depósito e parkings (veículo) e
# parking + clientes de cada cluster (entregadores). Veículo: tempo = distância. Entregador: tempo =
# vel × distância (1/3 da velocidade do veículo) e sem capacidade. Custos (fv, cv, fd, cd) = (1000, 10, 100, 1).
#
# Padrões: para cada cluster i, as partições dos seus clientes em até ML rotas a pé (listas ordenadas).
# Uma rota a pé que sai do parking em s volta em max(s + δ, ε) e só é viável se s ≤ L (espera permitida).
# Um padrão junta suas rotas: Δ = max δ, E = max ε, L = min L, dist = soma das distâncias a pé.
# P[l] guarda os padrões com até l entregadores que nenhum outro domina (dist, Δ, E menores; L maior).
#
# Enumeração (padrão): com corte. As rotas a pé crescem cliente a cliente em rótulos (dist, α, β, L) por
# (subconjunto atendido, último cliente); um rótulo morre se perde uma janela, se L < abertura do parking ou se
# nem voltando já dá para chegar ao depósito (o que só piora ao estender: Floyd–Warshall garante a desigualdade
# triangular), e rótulos dominados no mesmo estado saem. Depois, os padrões são as partições do cluster em até
# ML blocos com rota, combinando só as rotas não dominadas de cada bloco. Trocar uma rota por outra que a
# domina (dist, δ, ε menores; L maior) dá um padrão que domina o original, então P[l] não muda.
# forca_bruta = true enumera todas as partições ordenadas (números de Lah) — referência do auto-teste.
#
# Uso:
#   include("vrptwmd_parser.jl")
#   inst = read_vrptwmd(joinpath(@__DIR__, "toy_vrptwmd.txt"))
#   inst = read_vrptwmd(joinpath(@__DIR__, "Instancias", "Solomon_10_40", "C101_10_40.txt"))
#   inst.n, inst.K, inst.Q, inst.q[i], inst.a[i+1], inst.b[i+1], inst.d1[i+1, j+1], inst.P[l][k]   (i, j em 0..n)

dist_trunc(p, r) = floor(Int, sqrt((p[1] - r[1])^2 + (p[2] - r[2])^2))

function floyd!(d)
    m = size(d, 1)
    for k in 1:m, i in 1:m, j in 1:m
        d[i, j] = min(d[i, j], d[i, k] + d[k, j])
    end
    return d
end

function particoes(itens, k)                    # partições de itens em até k listas ordenadas
    isempty(itens) && return [Vector{Int}[]]
    out = Vector{Vector{Int}}[]
    for p in particoes(itens[2:end], k)
        for r in eachindex(p), j in 0:length(p[r])
            novo = deepcopy(p)
            insert!(novo[r], j + 1, itens[1])
            push!(out, novo)
        end
        length(p) < k && push!(out, vcat(p, [[itens[1]]]))
    end
    return out
end

const Rot = Tuple{Int,Int,Int,Int,Vector{Int}}  # (dist, α ou δ, β ou ε, L, clientes na ordem)
const Pad = Tuple{Int,Int,Int,Int,Vector{Rot}}  # (dist, Δ, E, L, rotas)

domina(x, y) = x[1] <= y[1] && x[2] <= y[2] && x[3] <= y[3] && x[4] >= y[4]

function insere!(fr, x)                         # mantém fr não dominado
    any(f -> domina(f, x), fr) && return
    filter!(f -> !domina(x, f), fr)
    push!(fr, x)
end

function enumera_bruta!(registra!, estende, fecha, m, ML)
    inicio = (0, 0, typemin(Int) ÷ 2, typemax(Int) ÷ 2, Int[])
    memo = Dict{Vector{Int},Union{Nothing,Rot}}()
    function rota(seq)
        x = inicio
        for h in seq
            x = estende(x, h)
            isnothing(x) && return nothing
        end
        return fecha(x)
    end
    for pt in particoes(collect(1:m), ML)
        rs = [get!(() -> rota(r), memo, r) for r in pt]
        any(isnothing, rs) || registra!(Vector{Rot}(rs))
    end
end

function enumera_corte!(registra!, estende, fecha, poda, m, ML)
    inicio = (0, 0, typemin(Int) ÷ 2, typemax(Int) ÷ 2, Int[])
    rotas = [Rot[] for S in 1:(1 << m) - 1]     # rotas[S]: rotas não dominadas que atendem exatamente S
    nivel = Dict{Tuple{Int,Int},Vector{Rot}}()
    for h in 1:m
        x = estende(inicio, h)
        (isnothing(x) || poda(x)) || push!(get!(Vector{Rot}, nivel, (1 << (h - 1), h)), x)
    end
    while !isempty(nivel)
        prox = Dict{Tuple{Int,Int},Vector{Rot}}()
        for ((S, _), xs) in nivel, x in xs
            insere!(rotas[S], fecha(x))
            for h in 1:m
                S >> (h - 1) & 1 == 1 && continue
                y = estende(x, h)
                (isnothing(y) || poda(y)) || insere!(get!(Vector{Rot}, prox, (S | 1 << (h - 1), h)), y)
            end
        end
        nivel = prox
    end
    function parte(R, blocos)                   # o bloco do menor cliente que falta vem primeiro
        if R == 0
            for rs in Iterators.product((rotas[S] for S in blocos)...)
                registra!(Rot[rs...])
            end
            return
        end
        length(blocos) == ML && return
        low, S = R & -R, R
        while S > 0                             # submáscaras de R que contêm low
            S & low != 0 && !isempty(rotas[S]) && parte(R ⊻ S, vcat(blocos, S))
            S = (S - 1) & R
        end
    end
    parte((1 << m) - 1, Int[])
end

function read_vrptwmd(path::AbstractString; ML = 3, vel = 3, forca_bruta = false)
    L = [split(l) for l in eachline(path) if !isempty(strip(l))]
    iv = findfirst(l -> l[1] == "VEHICLE", L)
    ik = findfirst(l -> l[1] == "CLU", L)
    ic = findfirst(l -> l[1] == "CUST", L)
    K, Q = parse.(Int, L[iv+2])
    clu = [parse.(Int, l) for l in L[ik+1:ic-1]]              # nº x y demanda a b serviço
    cus = [parse.(Int, l) for l in L[ic+1:end]]               # nº x y demanda a b serviço cluster
    n = length(clu) - 1
    a = [c[5] for c in clu]
    b = [c[6] for c in clu]
    d1 = floyd!([dist_trunc(p[2:3], r[2:3]) for p in clu, r in clu])
    clientes = [[c for c in cus if c[8] == i] for i in 1:n]
    q = [sum(c[4] for c in cs) for cs in clientes]
    q == [c[4] for c in clu[2:end]] || error("$path: demanda de cluster diferente da soma dos clientes")

    P = [NamedTuple[] for l in 1:ML]
    for i in 1:n
        cs = clientes[i]
        m = length(cs)
        pts = vcat([clu[i+1][2:3]], [c[2:3] for c in cs])     # local: 1 = parking, h+1 = cs[h]
        d2 = floyd!([dist_trunc(p, r) for p in pts, r in pts])
        ai, bi, volta = a[i+1], b[i+1], d1[i+1, 1]
        function estende(x, h)                                # rota parcial + cliente h, ou nothing
            dist, α, β, Lr, seq = x
            prev = isempty(seq) ? 1 : seq[end] + 1
            c, t = cs[h], vel * d2[prev, h+1]
            α += t
            β = max(β + t, c[5])                              # espera a janela abrir
            β > c[6] && return nothing
            Lr = min(Lr, c[6] - α)                            # sair depois de L atrasa este cliente
            return (dist + d2[prev, h+1], α + c[7], β + c[7], Lr, vcat(seq, h))
        end
        function fecha(x)                                     # volta ao parking: (dist, δ, ε, L, seq)
            u = x[5][end] + 1
            return (x[1] + d2[u, 1], x[2] + vel * d2[u, 1], x[3] + vel * d2[u, 1], x[4], x[5])
        end
        poda(x) = x[4] < ai || max(x[3], ai + x[2]) + vel * d2[x[5][end]+1, 1] + volta > b[1]
        fr = [Pad[] for l in 1:ML]
        function registra!(rs)
            Δ = maximum(r[2] for r in rs)
            E = max(maximum(r[3] for r in rs), ai + Δ)        # o veículo nunca chega antes de a_i
            Lp = min(minimum(r[4] for r in rs), bi)
            (Lp < ai || E + volta > b[1]) && return           # não dá para voltar ao depósito
            p = (sum(r[1] for r in rs), Δ, E, Lp, rs)
            for l in length(rs):ML
                insere!(fr[l], p)
            end
        end
        forca_bruta ? enumera_bruta!(registra!, estende, fecha, m, ML) :
                      enumera_corte!(registra!, estende, fecha, poda, m, ML)
        for l in 1:ML
            l == ML && isempty(fr[l]) && error("$path: cluster $i sem padrão viável")   # com l < ML pode faltar
            for p in sort(fr[l], by = p -> (p[1], p[2], p[3], -p[4]))
                push!(P[l], (i = i, k = length(p[5]), dist = p[1], Δ = p[2], E = p[3], L = p[4],
                             rotas = [[cs[h][1] for h in r[5]] for r in p[5]]))
            end
        end
    end
    return (name = splitext(basename(path))[1], n = n, K = K, Q = Q, ML = ML,
            custos = (1000, 10, 100, 1), q = q, a = a, b = b, d1 = d1,
            clientes = [[c[1] for c in cs] for cs in clientes], P = P)
end

# ---------- Auto-teste: julia vrptwmd_parser.jl ----------
if abspath(PROGRAM_FILE) == @__FILE__
    toy = read_vrptwmd(joinpath(@__DIR__, "toy_vrptwmd.txt"))
    @assert (toy.n, toy.K, toy.Q, sum(length.(toy.clientes)), toy.q) == (3, 25, 200, 8, [9, 17, 3])
    @assert toy.d1[0+1, 3+1] == 23                           # trunc(√(17² + 16²)) = trunc(23,3)
    # cluster 3: [7] volta em max(s+22, 108), L = 92; [6] em max(s+40, 101), L = 105; [6,7] perde a janela do 7
    p3(l) = [(p.dist, p.Δ, p.E, p.L) for p in toy.P[l] if p.i == 3]
    @assert p3(1) == [(12, 56, 142, 89)]                      # só [7,6] com 1 entregador
    @assert p3(2) == [(12, 56, 142, 89), (14, 40, 112, 92)]   # + [6] | [7]: E = max(108, 101, 72 + 40)

    c101 = read_vrptwmd(joinpath(@__DIR__, "Instancias", "Solomon_10_40", "C101_10_40.txt"))
    @assert (c101.n, sum(length.(c101.clientes)), c101.K, c101.Q, c101.b[1]) == (10, 40, 25, 200, 1236)

    # corte × força bruta: mesmos padrões (atributos) nas 145 instâncias; as rotas de cada padrão cobrem o cluster
    atr(inst) = [[(p.i, p.dist, p.Δ, p.E, p.L) for p in Pl] for Pl in inst.P]
    arqs = [f for dir in readdir(joinpath(@__DIR__, "Instancias"), join = true) for f in readdir(dir, join = true)]
    maxP = zeros(Int, 3)
    for f in arqs
        inst = read_vrptwmd(f)
        @assert all(inst.q .<= inst.Q) f
        @assert atr(inst) == atr(read_vrptwmd(f, forca_bruta = true)) f
        @assert all(sort(vcat(p.rotas...)) == sort(inst.clientes[p.i]) for Pl in inst.P for p in Pl) f
        maxP .= max.(maxP, length.(inst.P))
    end
    println("OK: toy + $(length(arqs)) instâncias VRPTWMD-2R (corte = força bruta); maior nº de padrões por l = 1, 2, 3: $maxP")
end
