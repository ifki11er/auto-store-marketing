"""장면 기획에 제시할 생활·여가 공간."""


LOCATIONS = (
    "city sidewalk", "residential neighborhood street", "downtown shopping street",
    "pedestrian plaza", "city crosswalk", "subway station entrance", "train station concourse",
    "bus stop", "outdoor shopping district", "shopping mall", "bookstore", "record shop",
    "cafe", "bakery", "restaurant", "outdoor restaurant terrace", "casual pub",
    "cocktail bar", "nightclub", "music venue", "movie theater lobby", "hotel lobby",
    "office lobby", "office workspace", "meeting room", "coworking space", "university campus",
    "home bedroom", "home living room", "home kitchen", "apartment hallway", "balcony",
    "rooftop terrace", "local market", "supermarket", "fitness studio", "gym",
    "dance studio", "city park", "riverside path", "riverside promenade", "lakeside",
    "harbor", "seaside promenade", "beach", "rocky coastline", "coastal boardwalk",
    "mountain trail", "mountain viewpoint", "snowy mountain", "ski resort", "forest trail",
    "woodland clearing", "campsite", "countryside lane", "open meadow", "orchard",
    "farm road", "botanical garden", "greenhouse", "museum", "art gallery",
    "indoor fashion runway", "outdoor festival grounds", "sports field", "tennis court",
    "swimming pool deck", "waterfront pier", "ferry terminal", "airport terminal",
    "historic town street", "village square", "roadside rest area", "resort terrace",
)


def location_candidates():
    return list(LOCATIONS)
