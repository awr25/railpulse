from __future__ import annotations

from typing import Any


class DarwinServiceState:
    """
    Accumulated live Darwin state for a single train service.

    Darwin Train Status messages are incremental, so information from
    successive updates must be merged rather than each new update
    replacing the previous state.

    Locations are stored as an ordered list rather than keyed only by
    TIPLOC because a service can visit the same TIPLOC more than once.
    """

    def __init__(
        self,
        rid: str,
        uid: str | None = None,
        service_date: str | None = None,
    ):
        self.rid = rid
        self.uid = uid
        self.service_date = service_date

        # Ordered sequence of location visits.
        self.locations: list[dict[str, Any]] = []

    def apply_schedule(self, schedule: dict[str, Any]) -> None:
        """
        Establish the complete passenger timetable for this service.

        A Darwin schedule provides the ordered passenger calling points for
        the journey. This forms the baseline onto which Train Status updates
        are overlaid.

        If live TS information was received before the schedule, preserve
        that information by merging it into the corresponding scheduled
        locations.
        """
        if schedule["rid"] != self.rid:
            raise ValueError(
                f"Schedule RID {schedule['rid']} does not match "
                f"service RID {self.rid}"
            )

        if self.uid is None:
            self.uid = schedule.get("uid")

        if self.service_date is None:
            self.service_date = schedule.get("service_date")

        # Preserve any live information accumulated before the schedule
        # arrived. The schedule itself becomes the authoritative source for
        # the ordered passenger route.
        previous_locations = self.locations

        self.locations = [
            location.copy()
            for location in schedule.get("calling_points", [])
        ]

        # Merge previously received live information back onto the complete
        # scheduled route. Missing values in the earlier TS data do not
        # overwrite timetable information supplied by the schedule.
        for previous_location in previous_locations:
            index = self._find_matching_location(previous_location)

            if index is None:
                # A TS update may contain an operational location that is not
                # part of the passenger schedule. Do not append it here:
                # once a complete schedule is available, that schedule defines
                # the passenger route used by RailPulse.
                continue

            current = self.locations[index]

            for key, value in previous_location.items():
                if value is not None:
                    # Timetable fields belong to the schedule baseline.
                    # Everything else may contain useful live information
                    # received before the schedule.
                    if key not in {
                        "scheduled_arrival",
                        "scheduled_departure",
                        "working_arrival",
                        "working_departure",
                        "location_type",
                    }:
                        current[key] = value

    def apply_update(self, update: dict[str, Any]) -> None:
        """
        Merge a parsed Darwin TS update into the current service state.
        """
        if update["rid"] != self.rid:
            raise ValueError(
                f"Update RID {update['rid']} does not match "
                f"service RID {self.rid}"
            )

        if self.uid is None:
            self.uid = update.get("uid")

        if self.service_date is None:
            self.service_date = update.get("service_date")

        update_locations = update.get("locations", [])

        if not self.locations:
            # The first sufficiently complete update establishes the
            # ordered route information that we currently know about.
            self.locations = [
                location.copy()
                for location in update_locations
            ]
            return

        for new_location in update_locations:
            index = self._find_matching_location(new_location)

            if index is None:
                # We have encountered a location visit not already in
                # our accumulated state. Preserve its position as best
                # we currently can by appending it.
                self.locations.append(new_location.copy())
                continue

            current = self.locations[index]

            # Darwin updates are incremental. A missing value in a new
            # update must not erase information received previously.
            for key, value in new_location.items():
                if value is not None:
                    current[key] = value

    def _find_matching_location(
        self,
        new_location: dict[str, Any],
    ) -> int | None:
        """
        Find the existing location visit corresponding to an update.

        TIPLOC alone is sufficient when it occurs only once in the
        accumulated service state.

        If the same TIPLOC occurs more than once, use scheduled/working
        timetable fields to distinguish the particular visit.
        """
        tiploc = new_location.get("tiploc")

        matching_indices = [
            index
            for index, current in enumerate(self.locations)
            if current.get("tiploc") == tiploc
        ]

        if not matching_indices:
            return None

        # If this TIPLOC occurs only once, a sparse Darwin update can
        # safely be associated with that visit.
        if len(matching_indices) == 1:
            return matching_indices[0]

        # The TIPLOC occurs more than once, so use timetable information
        # to distinguish between the visits.
        identifying_fields = (
            "scheduled_arrival",
            "scheduled_departure",
            "working_arrival",
            "working_departure",
            "working_pass",
        )

        for index in matching_indices:
            current = self.locations[index]

            comparable_fields = [
                field
                for field in identifying_fields
                if current.get(field) is not None
                and new_location.get(field) is not None
            ]

            if comparable_fields and all(
                current[field] == new_location[field]
                for field in comparable_fields
            ):
                return index

        # We cannot safely determine which occurrence this update belongs
        # to from the information supplied.
        return None

    def calling_points(self) -> list[dict[str, Any]]:
        """
        Return passenger calling points in route order.

        Public arrival/departure times identify locations relevant to
        the passenger timetable. Working-pass-only locations are not
        passenger calls and therefore do not count towards the model's
        stops_remaining feature.
        """
        return [
            location
            for location in self.locations
            if location.get("scheduled_arrival") is not None
            or location.get("scheduled_departure") is not None
        ]