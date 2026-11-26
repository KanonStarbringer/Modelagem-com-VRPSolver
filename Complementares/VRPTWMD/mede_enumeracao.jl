# Mede a enumeração de padrões do parser numa instância: julia mede_enumeracao.jl <arquivo> [bruta]
# Saída (uma linha CSV): instancia,n,metodo,segundos,GB_alocados,P1,P2,P3
include(joinpath(@__DIR__, "vrptwmd_parser.jl"))
f, bruta = ARGS[1], "bruta" in ARGS
read_vrptwmd(joinpath(@__DIR__, "toy_vrptwmd.txt"), forca_bruta = bruta)   # compila antes de medir
st = @timed read_vrptwmd(f, forca_bruta = bruta)
println(join([st.value.name, st.value.n, bruta ? "bruta" : "corte", round(st.time, digits = 2),
              round(st.bytes / 2^30, digits = 2), length.(st.value.P)...], ","))
