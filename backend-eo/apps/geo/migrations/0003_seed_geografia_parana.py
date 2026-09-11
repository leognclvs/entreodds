"""
Semeia a geografia da Liga pro Paraná (piloto, ver conversa) a partir de
dados REAIS do IBGE (mesorregiões/microrregiões/municípios/população
estimada 2026) — gerados por `apps.geo.management.commands.seed_geo_ibge`
e congelados aqui como dado estático (migração roda sem depender da API do
IBGE estar no ar no momento do deploy).

Regional = mesorregião oficial do IBGE (PR já tem exatamente as 10 que a
Liga usa, não precisou dividir/fundir). Microrregião = municípios
agrupados pelas microrregiões oficiais dentro de cada regional, com
municípios de mais de 100 mil habitantes virando microrregião sozinhos
(vão virar "Liga <Cidade> <classificação>" quando o admin criar a liga).
Nível Domicílio fica de fora de propósito — combinado que o admin cria
essa parte manualmente.

Para os outros 26 estados: rodar
`python manage.py seed_geo_ibge --uf <UF>` (não precisa de migração —
o comando já grava direto), ou congelar do mesmo jeito que esta aqui se
precisar do dado versionado/reprodutível no deploy.
"""

from django.db import migrations

ESTRUTURA_PR = [['centro-ocidental-paranaense', 'Centro Ocidental Paranaense', [['campo-mourao', 'Campo Mourão'], ['goioere-parte-3', 'Goioerê (Parte 3)'], ['goioere-parte-4', 'Goioerê (Parte 4)'], ['goioere-parte-5', 'Goioerê (Parte 5)'], ['goioere-parte-6', 'Goioerê (Parte 6)'], ['regiao-de-campo-mourao-parte-3', 'Região de Campo Mourão (Parte 3)'], ['regiao-de-campo-mourao-parte-5', 'Região de Campo Mourão (Parte 5)'], ['regiao-de-campo-mourao-parte-6', 'Região de Campo Mourão (Parte 6)'], ['regiao-de-campo-mourao-parte-7', 'Região de Campo Mourão (Parte 7)'], ['regiao-de-campo-mourao-parte-8', 'Região de Campo Mourão (Parte 8)']]], ['centro-oriental-paranaense', 'Centro Oriental Paranaense', [['jaguariaiva-parte-2', 'Jaguariaíva (Parte 2)'], ['jaguariaiva-parte-3', 'Jaguariaíva (Parte 3)'], ['jaguariaiva-parte-4', 'Jaguariaíva (Parte 4)'], ['ponta-grossa', 'Ponta Grossa'], ['regiao-de-ponta-grossa-parte-1', 'Região de Ponta Grossa (Parte 1)'], ['regiao-de-ponta-grossa-parte-2', 'Região de Ponta Grossa (Parte 2)'], ['telemaco-borba-parte-3', 'Telêmaco Borba (Parte 3)'], ['telemaco-borba-parte-4', 'Telêmaco Borba (Parte 4)'], ['telemaco-borba-parte-5', 'Telêmaco Borba (Parte 5)'], ['telemaco-borba-parte-6', 'Telêmaco Borba (Parte 6)']]], ['centro-sul-paranaense', 'Centro-Sul Paranaense', [['guarapuava', 'Guarapuava'], ['palmas-parte-1', 'Palmas (Parte 1)'], ['palmas-parte-2', 'Palmas (Parte 2)'], ['pitanga-parte-1', 'Pitanga (Parte 1)'], ['pitanga-parte-2', 'Pitanga (Parte 2)'], ['regiao-de-guarapuava-parte-3', 'Região de Guarapuava (Parte 3)'], ['regiao-de-guarapuava-parte-5', 'Região de Guarapuava (Parte 5)'], ['regiao-de-guarapuava-parte-6', 'Região de Guarapuava (Parte 6)'], ['regiao-de-guarapuava-parte-7', 'Região de Guarapuava (Parte 7)'], ['regiao-de-guarapuava-parte-8', 'Região de Guarapuava (Parte 8)']]], ['metropolitana-de-curitiba', 'Metropolitana de Curitiba', [['almirante-tamandare', 'Almirante Tamandaré'], ['araucaria', 'Araucária'], ['campo-largo', 'Campo Largo'], ['cerro-azul', 'Cerro Azul'], ['colombo', 'Colombo'], ['curitiba', 'Curitiba'], ['fazenda-rio-grande', 'Fazenda Rio Grande'], ['lapa', 'Lapa'], ['paranagua', 'Paranaguá'], ['pinhais', 'Pinhais'], ['piraquara', 'Piraquara'], ['regiao-de-curitiba', 'Região de Curitiba'], ['regiao-de-paranagua', 'Região de Paranaguá'], ['rio-negro', 'Rio Negro'], ['sao-jose-dos-pinhais', 'São José dos Pinhais']]], ['noroeste-paranaense', 'Noroeste Paranaense', [['cianorte-parte-1', 'Cianorte (Parte 1)'], ['cianorte-parte-2', 'Cianorte (Parte 2)'], ['paranavai-parte-3', 'Paranavaí (Parte 3)'], ['paranavai-parte-4', 'Paranavaí (Parte 4)'], ['paranavai-parte-5', 'Paranavaí (Parte 5)'], ['paranavai-parte-6', 'Paranavaí (Parte 6)'], ['regiao-de-umuarama-parte-2', 'Região de Umuarama (Parte 2)'], ['regiao-de-umuarama-parte-3', 'Região de Umuarama (Parte 3)'], ['regiao-de-umuarama-parte-4', 'Região de Umuarama (Parte 4)'], ['umuarama', 'Umuarama']]], ['norte-central-paranaense', 'Norte Central Paranaense', [['apucarana', 'Apucarana'], ['arapongas', 'Arapongas'], ['astorga', 'Astorga'], ['cambe', 'Cambé'], ['faxinal', 'Faxinal'], ['florai', 'Floraí'], ['ivaipora', 'Ivaiporã'], ['londrina', 'Londrina'], ['maringa', 'Maringá'], ['porecatu', 'Porecatu'], ['regiao-de-apucarana', 'Região de Apucarana'], ['regiao-de-londrina', 'Região de Londrina'], ['regiao-de-maringa', 'Região de Maringá'], ['sarandi', 'Sarandi']]], ['norte-pioneiro-paranaense', 'Norte Pioneiro Paranaense', [['assai-parte-1', 'Assaí (Parte 1)'], ['assai-parte-2', 'Assaí (Parte 2)'], ['cornelio-procopio-parte-2', 'Cornélio Procópio (Parte 2)'], ['cornelio-procopio-parte-3', 'Cornélio Procópio (Parte 3)'], ['cornelio-procopio-parte-4', 'Cornélio Procópio (Parte 4)'], ['ibaiti-parte-1', 'Ibaiti (Parte 1)'], ['ibaiti-parte-2', 'Ibaiti (Parte 2)'], ['jacarezinho', 'Jacarezinho'], ['wenceslau-braz-parte-1', 'Wenceslau Braz (Parte 1)'], ['wenceslau-braz-parte-2', 'Wenceslau Braz (Parte 2)']]], ['oeste-paranaense', 'Oeste Paranaense', [['cascavel', 'Cascavel'], ['foz-do-iguacu', 'Foz do Iguaçu'], ['regiao-de-cascavel-parte-1', 'Região de Cascavel (Parte 1)'], ['regiao-de-cascavel-parte-2', 'Região de Cascavel (Parte 2)'], ['regiao-de-foz-do-iguacu-parte-1', 'Região de Foz do Iguaçu (Parte 1)'], ['regiao-de-foz-do-iguacu-parte-2', 'Região de Foz do Iguaçu (Parte 2)'], ['regiao-de-toledo-parte-2', 'Região de Toledo (Parte 2)'], ['regiao-de-toledo-parte-3', 'Região de Toledo (Parte 3)'], ['regiao-de-toledo-parte-4', 'Região de Toledo (Parte 4)'], ['toledo', 'Toledo']]], ['sudeste-paranaense', 'Sudeste Paranaense', [['irati-parte-1', 'Irati (Parte 1)'], ['irati-parte-2', 'Irati (Parte 2)'], ['prudentopolis-parte-1', 'Prudentópolis (Parte 1)'], ['prudentopolis-parte-3', 'Prudentópolis (Parte 3)'], ['prudentopolis-parte-4', 'Prudentópolis (Parte 4)'], ['sao-mateus-do-sul-parte-1', 'São Mateus do Sul (Parte 1)'], ['sao-mateus-do-sul-parte-2', 'São Mateus do Sul (Parte 2)'], ['uniao-da-vitoria-parte-1', 'União da Vitória (Parte 1)'], ['uniao-da-vitoria-parte-3', 'União da Vitória (Parte 3)'], ['uniao-da-vitoria-parte-4', 'União da Vitória (Parte 4)']]], ['sudoeste-paranaense', 'Sudoeste Paranaense', [['capanema-parte-1', 'Capanema (Parte 1)'], ['capanema-parte-2', 'Capanema (Parte 2)'], ['francisco-beltrao', 'Francisco Beltrão'], ['pato-branco-parte-2', 'Pato Branco (Parte 2)'], ['pato-branco-parte-3', 'Pato Branco (Parte 3)'], ['pato-branco-parte-4', 'Pato Branco (Parte 4)'], ['regiao-de-francisco-beltrao-parte-3', 'Região de Francisco Beltrão (Parte 3)'], ['regiao-de-francisco-beltrao-parte-4', 'Região de Francisco Beltrão (Parte 4)'], ['regiao-de-francisco-beltrao-parte-5', 'Região de Francisco Beltrão (Parte 5)'], ['regiao-de-francisco-beltrao-parte-6', 'Região de Francisco Beltrão (Parte 6)']]]]


def semear(apps, schema_editor):
    GeoPais = apps.get_model("geo", "GeoPais")
    GeoEstado = apps.get_model("geo", "GeoEstado")
    GeoRegional = apps.get_model("geo", "GeoRegional")
    GeoCidade = apps.get_model("geo", "GeoCidade")

    pais, _ = GeoPais.objects.get_or_create(codigo="BR", defaults={"nome": "Brasil"})
    estado, _ = GeoEstado.objects.get_or_create(pais=pais, codigo="PR", defaults={"nome": "Paraná"})

    for codigo_regional, nome_regional, microrregioes in ESTRUTURA_PR:
        regional, _ = GeoRegional.objects.get_or_create(
            estado=estado, codigo=codigo_regional, defaults={"nome": nome_regional},
        )
        for codigo_micro, nome_micro in microrregioes:
            GeoCidade.objects.get_or_create(
                regional=regional, codigo=codigo_micro, defaults={"nome": nome_micro},
            )


def reverter(apps, schema_editor):
    GeoEstado = apps.get_model("geo", "GeoEstado")
    GeoEstado.objects.filter(codigo="PR").delete()  # cascade apaga regionais/microrregioes junto


class Migration(migrations.Migration):
    dependencies = [
        ("geo", "0002_alter_geobairro_options_alter_geocidade_options_and_more"),
    ]

    operations = [
        migrations.RunPython(semear, reverter),
    ]
