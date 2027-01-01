"""Photo-derived facade specifications for corridor buildings along
Hrushevskoho, Volodymyrskyi Descent, Poshtova Square, and Sahaidachnoho #1-#6.
"""

from __future__ import annotations

from hrushevskoho_podil_kit import C

# Key: OSM way/relation ID -> styling override for corridor house builder
HOUSES: dict[int, dict] = {
    # #28/2 Arsenalets (start landmark, mint-sage brick + dark charcoal plinth)
    32554587: dict(wall=C["mint_sage"], trim=C["white"], plinth=C["charcoal_plinth"], roof=C["steel"], floors=5),
    # #2/28 corner next to #28/2
    32554602: dict(wall=C["hrush4_cream"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=5),
    # #18/2 Verkhovna Rada corpus 2
    32554490: dict(wall=C["rada_ivory"], trim=C["white"], plinth=C["granite"], roof=C["steel"], floors=2),
    # #16 Hrushevskoho
    159153466: dict(wall=C["warm_cream"], trim=C["white"], plinth=C["granite"], roof=C["dark_mansard"], floors=4),
    # #14/1 State Guard Administration
    33728622: dict(wall=C["grey_stucco"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=5),
    # #8/16 mansard corner just NW of Cabinet of Ministers
    62805158: dict(wall=C["grey_stucco"], trim=C["white"], plinth=C["charcoal_plinth"], roof=C["dark_mansard"], floors=4),
    # #4 Hrushevskoho (cream/beige tile facade + terracotta frieze)
    388396963: dict(wall=C["hrush4_cream"], trim=C["hrush4_frieze"], plinth=C["charcoal_plinth"], roof=C["roof"], floors=6),
    # #4-A, #4-B behind #4
    161019199: dict(wall=C["ochre_podil"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=5),
    114585739: dict(wall=C["hrush4_cream"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=3),
    # #1/2 Hrushevskoho
    388396964: dict(wall=C["hrush4_cream"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=7),
    # Hotel Riviera (#15) on Poshtova Square SW corner
    112474666: dict(wall=C["riviera_peach"], trim=C["white"], plinth=C["riviera_granite"], roof=C["dark_mansard"], floors=7),
    # Poshtova station #2
    45588159: dict(wall=C["nativity_white"], trim=C["nativity_gold"], plinth=C["granite"], roof=C["library_roof"], floors=2),
    # Sahaidachnoho #6 next to #4
    45588167: dict(wall=C["pink_podil"], trim=C["white"], plinth=C["sahaid_maroon"], roof=C["sahaid_roof"], floors=3),
    # Sahaidachnoho #11 BC Volodymyrskyi
    155973384: dict(wall=C["ochre_podil"], trim=C["white"], plinth=C["granite"], roof=C["roof"], floors=7),
    # Sahaidachnoho #1
    498838314: dict(wall=C["hrush4_cream"], trim=C["white"], plinth=C["granite"], roof=C["dark_mansard"], floors=9),
}
