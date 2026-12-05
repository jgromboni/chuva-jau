# Chuva no Rio Jaú

Mapa ao vivo da bacia do Rio Jaú (SP): radar de chuva animado, previsão hora a hora das próximas 48 h e as camadas que dizem onde a água chega primeiro.

- **Radar:** IPMet/Unesp (Bauru), via API pública do RainViewer, com as últimas 2 h em quadros de 10 min. O plano gratuito vai só até o zoom 7 e é para uso pessoal ou educacional.
- **Previsão:** Open-Meteo (melhor combinação de ECMWF, GFS e ICON), com média de 7 pontos dentro da bacia.
- **Bacia e drenagem:** Copernicus DEM 30 m, com o Rio Jaú (OpenStreetMap/Overture) gravado no relevo. A bacia tem 423 km² até a saída da cidade.
- **Fundo de vale:** HAND menor que 3 m, ou seja, terreno até 3 m acima da drenagem.
- **Áreas de risco e pluviômetros:** Plano de Contingência 2024 da Defesa Civil de Jaú. As posições são aproximadas, pelo nome da rua ou do local.

O site é estático e roda direto do GitHub Pages. Os scripts em `scripts/` regeneram as camadas de `data/`.
