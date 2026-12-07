"""
Diagnostic comparison of HSP and Darwin route representations.

Step 1 examines representative historical HSP services to establish
exactly what RailPulse currently treats as a calling-point sequence.

No network requests are made.
"""

from pathlib import Path

from railpulse.data.collector import load_cached_services


PROJECT_ROOT = Path(__file__).resolve().parents[1]

HSP_CACHE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "hsp"
    / "cbg_kgx"
    / "services"
)

ORIGIN = "CBG"
DESTINATION = "KGX"


def main() -> None:
    services = load_cached_services(HSP_CACHE)

    print(f"Loaded {len(services):,} HSP service rows")
    print(f"Unique services: {services['rid'].nunique():,}")

    # Find services that contain both our model origin and destination.
    locations_by_rid = services.groupby("rid")["location"].agg(set)

    candidate_rids = [
        rid
        for rid, locations in locations_by_rid.items()
        if ORIGIN in locations and DESTINATION in locations
    ]

    print(
        f"Services containing both {ORIGIN} and {DESTINATION}: "
        f"{len(candidate_rids):,}"
    )

    if not candidate_rids:
        print("No suitable services found.")
        return

    # Use the first suitable service simply as a structural example.
    rid = candidate_rids[0]

    service = (
        services[services["rid"] == rid]
        .sort_values("sequence")
        .copy()
    )

    # Restrict the display to the part of the service from Cambridge
    # onwards. This is the section relevant to the RailPulse model.
    cbg_sequence = service.loc[
        service["location"] == ORIGIN,
        "sequence",
    ].iloc[0]

    kgx_sequence = service.loc[
        service["location"] == DESTINATION,
        "sequence",
    ].iloc[0]

    corridor = service[
        (service["sequence"] >= cbg_sequence)
        & (service["sequence"] <= kgx_sequence)
    ]

    print()
    print(f"Example RID: {rid}")
    print(f"Date: {service['date'].iloc[0]}")
    print()
    print(f"{ORIGIN} -> {DESTINATION} HSP calling points:")
    print()

    print(
        corridor[
            [
                "sequence",
                "location",
                "scheduled_arrival",
                "scheduled_departure",
            ]
        ].to_string(index=False)
    )

    print()
    print(
        "Number of HSP calling points "
        f"{ORIGIN} -> {DESTINATION}: {len(corridor)}"
    )

    print(
        "Stops remaining immediately after departure from "
        f"{ORIGIN}: {int(kgx_sequence - cbg_sequence)}"
    )


if __name__ == "__main__":
    main()
