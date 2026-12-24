# ¿Quién metió más canastas?

[Darci Kracht, Kent State University, Some Examples of Simpson's Paradox in Basketball Statistics. https://www.math.kent.edu/~darci/simpson/bballexamples.html]
The more difficult 3-pointers made up a much higher percentage of Huffman's attempts than Bedford's.
[Cálculo exacto reproducible del ejemplo ficticio del episodio. Archivo auditar.py. No son resultados de un partido real.]
La regla del juego es contar una canasta por cada tiro que entra, desde cualquiera de las líneas. Cada tiro se representa con una ficha y se marca cada acierto con una estrella. Ana y Leo hacen cinco tiros cada uno. Ana acierta uno de uno cerca y uno de cuatro lejos. Leo acierta tres de cuatro cerca y cero de uno lejos. Ana tiene mayor proporción de aciertos en cada distancia, pero al juntar los tiros de ambas distancias Leo logra tres canastas y Ana dos.
[Demostración aritmética verificada con fracciones exactas. Ejemplo original conforme al efecto de Simpson que ilustra Kracht.]
El reparto desigual de los tiros por distancia invierte la comparación al juntar las fichas porque oculta que Leo tira cuatro veces de cerca y Ana cuatro de lejos, siendo los tiros cercanos los más acertados para ambos. Es un ejemplo de la paradoja de Simpson.
[Segunda ronda hipotética comprobada en auditar.py con las mismas fracciones iniciales.]
Al igualar los intentos en cuatro por jugador desde cada distancia y mantener la proporción de aciertos de cada jugador en cada línea, Ana consigue cuatro más uno, cinco en total, y Leo tres más cero, tres en total. Ana gana porque mantiene la ventaja de puntería en cada línea y las dos líneas ahora pesan lo mismo para los dos jugadores.

Referencia adicional de Cleveland State University. https://www.csuohio.edu/sites/default/files/92-2015.pdf
