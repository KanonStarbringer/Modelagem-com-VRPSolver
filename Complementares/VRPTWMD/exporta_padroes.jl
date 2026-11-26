# Exporta os dados que o vrptwmd_hexaly.py usa (os mesmos padrões e distâncias do modelo VRPSolver).
#   julia exporta_padroes.jl                 -> todas as instâncias de Instancias_m/
#   julia exporta_padroes.jl <arq> [<arq>…]  -> só essas
# Saída: Instancias_m/padroes/<nome>.dat
#   n K Q b0 / a_1..a_n / b_1..b_n / q_1..q_n / d1 (n+1 linhas, 0 = depósito) / npad / "i k dist Δ E L" por padrão
# Os padrões são a união dos P[l] (k = nº de rotas a pé): um veículo com l entregadores usa os de k ≤ l.
include(joinpath(@__DIR__, "vrptwmd_parser.jl"))

arqs = isempty(ARGS) ? readdir(joinpath(@__DIR__, "Instancias_m"), join = true) : ARGS
saida = joinpath(@__DIR__, "Instancias_m", "padroes")
mkpath(saida)
for f in filter(isfile, arqs)
    t = @elapsed inst = read_vrptwmd(f)
    U = unique([(p.i, p.k, p.dist, p.Δ, p.E, p.L) for Pl in inst.P for p in Pl])
    open(joinpath(saida, inst.name * ".dat"), "w") do io
        println(io, inst.n, " ", inst.K, " ", inst.Q, " ", inst.b[1])
        println(io, join(inst.a[2:end], " "))
        println(io, join(inst.b[2:end], " "))
        println(io, join(inst.q, " "))
        for i in 1:inst.n+1
            println(io, join(inst.d1[i, :], " "))
        end
        println(io, length(U))
        foreach(u -> println(io, join(u, " ")), U)
    end
    println(inst.name, ": ", length(U), " padrões em ", round(t, digits = 1), " s")
    flush(stdout)
end
