import re
from typing import List

from kicad_sym import KicadSymbol
from rules_symbol.rule import KLCRule


class Rule(KLCRule):
    """Footprint filters should match all appropriate footprints"""

    def __init__(self, component: KicadSymbol):
        super().__init__(component)

        self.bad_filters: List[str] = []

    def checkFilters(self, filters: List[str]) -> None:

        self.bad_filters = []

        for fp_filter in filters:
            errors = []
            # Filter must contain a "*" wildcard
            if "*" not in fp_filter:
                errors.append("Does not contain wildcard ('*') character")

            else:
                if not fp_filter.endswith("*"):
                    errors.append("Does not end with ('*') character")

            if fp_filter.count(":") > 1:
                errors.append("Filter should not contain more than one (':') character")

            if errors:
                self.error(
                    "Footprint filter '{fp_filter}' not correctly formatted".format(
                        fp_filter=fp_filter
                    )
                )

                for error in errors:
                    self.errorExtra(error)

                self.bad_filters.append(fp_filter)

            # Extra warnings
            if (
                re.search(
                    r"(SOIC|SOIJ|SIP|DIP|SO|SOT-\d+"
                    r"|SOT\d+|QFN|DFN|QFP|SOP|TO-\d+"
                    r"|VSO|PGA|BGA|LLC|LGA)"
                    r"-\d+[W-_\*\?$]+",
                    fp_filter,
                    flags=re.IGNORECASE,
                )
                is not None
            ):
                self.warning(
                    "Footprint filter '{fp_filter}' seems to contain pin-number, but"
                    " should not!".format(fp_filter=fp_filter)
                )
            if ("-" in fp_filter) or ("_" in fp_filter):
                self.warning(
                    "Minuses and underscores in footprint filter '{fp_filter}' should be"
                    " escaped with '?' or '*'.".format(fp_filter=fp_filter)
                )

            #  If not all pins are present in the symbol (e.g. NC-pins)
            #  the pin-count has to be part of the footprint filter
            # see if any pins are missing, won't work if all NC pins have higher numbers
            # than the last connected pin
            int_pins = []
            for pin in self.component.pins:
                try:
                    int_pins.append(int(pin.number))
                except ValueError:
                    pass

            if int_pins:
                missing_pins = []
                for i in range(1, max(int_pins) + 1):
                    if i not in int_pins:
                        missing_pins.append(i)

                if missing_pins:
                    filter_pin_re = re.search(
                        r"^[^*?]*"  # package must not have separators (like Infineon*PG*DSO*85*)
                        # this allows variations (like PQFN) without including manufaturer-specific
                        # packages, which may not specify number of pins
                        r"(SOIC|SOIJ|SIP|DIP|SO|SOT\?\d+|SOT\d+|QFN|DFN|QFP|SOP|TO\?\d+|"
                        r"VSO|PGA|BGA|LLC|LGA)"
                        r"(\?(?P<padcount>\d+))?[W-_*?$]+",
                        fp_filter)
                    if filter_pin_re:
                        filter_padcount = filter_pin_re.group("padcount")

                        # no  pincount in filter but pins are missing
                        if not filter_padcount:
                            self.warning(
                                "The symbol has omitted pins, but footprint filter '{fp_filter}' "
                                "does not include the pad count".format(fp_filter=fp_filter)
                            )
                        else:
                            total_pad_count = int(filter_padcount)

                            exposed_pad_re = re.search(r"[?*](?P<ep_count>\d+)EP[?*]", fp_filter)
                            if exposed_pad_re:
                                total_pad_count += int(exposed_pad_re.group("ep_count"))

                            # pincount in filter doesn't agree with number of pins on symbol
                            if total_pad_count < max(int_pins):
                                self.warning(
                                    "The symbol has omitted pins and has at least {int_pins} "
                                    "pins but footprint filter pad count is {padcount}"
                                    .format(int_pins=(max(int_pins)),
                                            padcount=filter_padcount)
                                )

    def check(self) -> bool:
        """
        Proceeds the checking of the rule.
        """
        ds = self.component.get_property("Datasheet")
        fp = self.component.get_property("Footprint")

        # No FP and DS is '~' -> looks like a virtual root symbol
        # Be careful not to use logic here that uses "doesn't have filters"
        # as a condition, as that's what we're checking for.
        maybe_virtual_root = (fp and not fp.value) and (ds and ds.value == "~")

        should_have_filters = not (
            self.component.is_graphic_symbol()
            or self.component.is_power_symbol()
            or maybe_virtual_root
        )

        # If it's a graphic or power symbol, it should not have filters
        # but virtual root symbols might have them
        should_not_have_filters = (
            self.component.is_graphic_symbol() or self.component.is_power_symbol()
        )

        filters = self.component.get_fp_filters()

        if should_have_filters:
            if not filters:
                self.warning("No footprint filters defined")
        elif should_not_have_filters:
            if filters:
                looks_like = None
                if self.component.is_graphic_symbol():
                    looks_like = "graphic symbol"
                elif self.component.is_power_symbol():
                    looks_like = "power symbol"
                else:
                    raise ValueError("Unexpected no-filter symbol type")

                if looks_like:
                    self.warning(
                        f"This symbol looks like a {looks_like}, but it has footprint"
                        " filters defined:"
                    )
                    for f in filters:
                        self.warningExtra(f)

        self.checkFilters(filters)
        return len(self.bad_filters) > 0

    def fix(self) -> None:
        """
        Proceeds the fixing of the rule, if possible.
        """

        self.info("FIX: not supported")
