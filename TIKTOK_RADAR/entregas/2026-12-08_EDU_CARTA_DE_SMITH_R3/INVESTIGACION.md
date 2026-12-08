# Investigación · La carta de Smith

Serie de ingenieria. Vestuario de Miga · Camisa de cuadros.

## Consultas

- Smith chart transmission line impedance matching
- Smith chart transmission line impedance matching physical mechanism experiment

Google Scholar · resultados recuperados

## Evidencia seleccionada

- mecanismo · Google Scholar (SerpApi) · [Antenna impedance matching–simplified](https://www.researchgate.net/profile/Smrity-Dwivedi/post/Impedance_matching_of_a_low_frequency_antenna/attachment/6182271db3729f0f61909705/AS%3A1085939854127104%401635919645923/download/311.pdf)
  … A Smith chart can be used to perform an impedance match by bringing impedance to the center of the chart, … transmission line to bring the impedance on the Smith chart to reach the unit …
- mecanismo · OpenAlex Scholarly Index · [Smith Chart and Impedance Matching](https://doi.org/10.1002/9781119598961.ch7)
  This chapter introduces the concept of the transmission line (TL) theory, impedance matching, and how the Smith Chart can be used for impedance matching.

## Verificación del ejemplo del banco de Miga

Para una línea ideal de referencia real de 50 Ω y una resistencia de 100 Ω, la impedancia normalizada es 2 y el coeficiente de reflexión en la carga es (100 − 50)/(100 + 50) = 1/3. La fracción de potencia reflejada es el cuadrado del módulo, 1/9. Desplazar el plano de medida por una línea sin pérdidas de la misma impedancia de referencia cambia la fase y conserva el módulo. Dos resistencias ideales de 100 Ω en paralelo presentan 50 Ω y llevan la lectura al centro. Los ejemplos y el guion se verificaron durante la reedición. [Michael Steer, Smith Chart](https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Fundamentals_of_Microwave_and_RF_Design_%28Steer%29/08%3A_Graphical_Network_Analysis/8.03%3A_Smith_Chart) · [Keysight, manual del analizador](https://www.keysight.com/ci/en/assets/9018-40023/user-manuals/9018-40023.pdf)

La comprobación numérica con scikit-rf 2.3.0 dio coeficientes de reflexión de 1/3 y 0 para las cargas de 100 Ω y 50 Ω. Al variar la longitud eléctrica de la línea ideal en once posiciones, la fracción de potencia reflejada por la carga de 100 Ω se mantuvo en 1/9.
