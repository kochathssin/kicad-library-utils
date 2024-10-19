import math
import re
import warnings
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import chain, groupby

import kicad_sym
from DrawingElements import Drawing, DrawingPin, DrawingRectangle, ElementFill
from Point import Point


@dataclass(eq=False)
class ChipPin:
    num: str  # may also be an BGA pin coordinate
    name: str
    pintype: str
    altfuncs: list = field(default_factory=list)
    graphical_type: str = "other"
    electrical_type: str = "input"
    unit: int = None

    def draw(
        self,
        drawing,
        pin_length=100,
        direction="left",
        x=0,
        y=0,
        visible=True,
        stacks=[],
    ):
        visibility = (
            DrawingPin.PinVisibility.VISIBLE
            if visible
            else DrawingPin.PinVisibility.INVISIBLE
        )  # NOQA
        orientation = getattr(DrawingPin.PinOrientation, direction.upper())
        el_type = getattr(
            DrawingPin.PinElectricalType, f"EL_TYPE_{self.electrical_type.upper()}"
        )

        # invisible stacked power pins should have passive electrical type or the linter gets angry
        if self.electrical_type == "power_input" and not visible:
            el_type = DrawingPin.PinElectricalType.EL_TYPE_PASSIVE

        for stacked_pin in stacks:
            stacked_pin.draw(drawing, pin_length, direction, x, y, visible=False)

        drawing.append(
            DrawingPin(
                Point(x, y),
                self.num,
                orientation=orientation,
                visibility=visibility,
                pin_length=pin_length,
                name=self.name,
                altfuncs=self.altfuncs,
                el_type=el_type,
                unit_idx=self.unit,
            )
        )


def pinkey(pin):
    """Split pin name into alphabetic and numeric parts and parse numeric parts, for
    sorting. Example:

    'DDR1_DQ15B' -> ('DDR', 1, '_DQ', 15, 'B')
    """
    return tuple(
        [
            int(num) if num else char
            for num, char in re.findall("([0-9]+)|([^0-9]+)", pin.name)
        ]
    )


def split_pin_groups_by_name(pins, expr=r".*"):
    """Split pin list by either a regex or a list of regexes.

    If a single regex is given: Split list into one group for each distinct match value.
    E.g. for input P1A, P1B, P2A, P2B:

    'P.' -> [P1A, P1B], [P2A, P2B]

    If a list of regexis is given: Split the list into one group for each matching regex.
    e.g. for input USB_DP, USB_DM, ANA0, ANA1:

    ['USB.*', 'ANA.*'] -> [USB_DP, USB_DM], [ANA0, ANA1]
    """
    if isinstance(expr, str):
        pins = sorted(
            ((re.match(expr, pin.name).group(0), pin) for pin in pins),
            key=lambda e: e[0],
        )
    else:
        expr = [re.compile(e) for e in [*expr, r".*"]]

        def match_pin(pin):
            return next(i for i, e in enumerate(expr) if e.fullmatch(pinkey(pin)[0]))

        pins = sorted(((match_pin(pin), pin) for pin in pins), key=lambda e: e[0])
    return [
        [e for key, e in group] for _key, group in groupby(pins, key=lambda e: e[0])
    ]


# [[1,2,3],[],[],[4,5,6],[7,8,9],10,11,12,[]] ->  [1, 2, 3, None, 4, 5, 6, None, 7, 8, 9, None, 10, 11, 12]
def spaced_pins(groups):
    last_type = None
    for pin_or_group in groups:
        if isinstance(pin_or_group, ChipPin):
            if last_type not in (ChipPin, None):
                yield None

            yield pin_or_group
            last_type = ChipPin

        elif pin_or_group is None:
            yield pin_or_group
            last_type = None

        else:
            if not pin_or_group:
                continue

            if last_type is not None:
                yield None

            last_type = list
            yield from pin_or_group


def filter_unit(unit, pins):
    for pin_or_group in pins:
        if isinstance(pin_or_group, ChipPin):
            if pin_or_group.unit == unit:
                yield pin_or_group
        else:
            yield [pin for pin in pin_or_group if pin.unit == unit]


def assign_unit(unit, pins):
    for pin_or_group in pins:
        if isinstance(pin_or_group, ChipPin):
            pin_or_group.unit = unit
        else:
            for pin in pin_or_group:
                pin.unit = unit


@dataclass
class ChipSymbol:
    """Draws a square chip symbol. You can give it pins for each of the four sides, and it will automatically layout
    them in a sensible way."""

    name: str = None
    footprint: str = None
    footprint_filters: str = None
    description: str = None
    datasheet: str = None
    keywords: list = field(default_factory=list)
    reference: str = "U"
    # Working storage for pins that are later assigned to one of the four sides using assign_pins
    pins: list = field(default_factory=list)
    pins_top: list = field(default_factory=list)
    pins_left: list = field(default_factory=list)
    pins_bottom: list = field(default_factory=list)
    pins_right: list = field(default_factory=list)
    pin_stacks: list = field(default_factory=list)
    num_units = 0
    unit_names: dict = field(default_factory=dict)

    def save(self, lib):
        # Make the symbol
        symbol = kicad_sym.KicadSymbol.new(
            self.name,
            lib.filename,
            self.reference,
            self.footprint,
            self.datasheet,
            self.keywords,
            self.description,
            self.footprint_filters,
            unit_names=self.unit_names,
        )
        longest_pin_num = max(len(str(pin.num)) for pin in self.all_pins())
        pin_length = (
            100 if longest_pin_num < 3 else (150 if longest_pin_num == 3 else 200)
        )

        no_unit_pins = list(filter_unit(None, self.all_pins()))
        if no_unit_pins:
            if self.num_units == 0:
                assign_unit(1, no_unit_pins)
            else:
                warnings.warn(
                    "Warning: Pins have no assigned unit: {[pin.name for pin in no_unit_pins]}"
                )

        for i in range(1, max(2, self.num_units + 1)):
            self.save_unit(symbol, i, pin_length)

        lib.symbols.append(symbol)
        return symbol

    def save_unit(self, symbol, unit, pin_length):
        # Calculate the width of the symbol
        # Newstroke at font size 50 mil has characters around 50 mil width.
        approx_newstroke_text_width = lambda s: len(s) * 47  # returns mil # NOQA
        name_width = lambda pins: (
            max(approx_newstroke_text_width(p.name) for p in pins if p) if pins else 0
        )  # NOQA

        pin_stack_tops = {stack[0]: stack[1:] for stack in self.pin_stacks}
        pin_stack_bottoms = {pin for stack in self.pin_stacks for pin in stack[1:]}

        remove_stacked = lambda pins: [
            pin for pin in pins if not pin in pin_stack_bottoms
        ]  # NOQA

        spaced_left = remove_stacked(spaced_pins(filter_unit(unit, self.pins_left)))
        spaced_right = remove_stacked(spaced_pins(filter_unit(unit, self.pins_right)))
        spaced_top = remove_stacked(spaced_pins(filter_unit(unit, self.pins_top)))
        spaced_bottom = remove_stacked(spaced_pins(filter_unit(unit, self.pins_bottom)))

        name_width_sides = name_width(spaced_left + spaced_right)

        # Calculate height of the symbol
        top_bottom_label_height = (
            max(name_width(spaced_top), name_width(spaced_bottom)) * 2 + 300
        )
        box_height = max(
            top_bottom_label_height,
            len(spaced_left) * 100 + 300,
            len(spaced_right) * 100 + 300,
        )
        box_height = math.ceil(box_height / 100) * 100

        top_width, bottom_width = len(spaced_top) * 100, len(spaced_bottom) * 100
        pin_width_top_bottom = max(top_width, bottom_width)

        if pin_length == 150:
            box_width = (
                math.ceil(
                    (name_width_sides + pin_width_top_bottom + name_width_sides + 50)
                    / 100
                )
                * 100
            )
            if box_width % 200 == 0:
                box_width += 100
        else:
            box_width = (
                math.ceil(
                    (name_width_sides + pin_width_top_bottom + name_width_sides + 100)
                    / 200
                )
                * 200
            )

        off_x, off_y = 0, 0
        if pin_length == 150:
            off_y = 50
            box_height -= 100

            if box_width % 200 == 100:
                off_x = -50

        drawing = Drawing(unit=unit)
        drawing.append(
            DrawingRectangle(
                Point(0, 0),
                Point(box_width, box_height),
                fill=ElementFill.FILL_BACKGROUND,
            )
        )

        for i, pin in enumerate(spaced_left, start=2):
            if pin:
                pin.draw(
                    drawing,
                    pin_length,
                    "right",
                    x=-pin_length,
                    y=box_height - i * 100 + off_y,
                    stacks=pin_stack_tops.get(pin, []),
                )

        for i, pin in enumerate(spaced_right, start=2):
            if pin:
                pin.draw(
                    drawing,
                    pin_length,
                    "left",
                    x=box_width + pin_length,
                    y=box_height - i * 100 + off_y,
                    stacks=pin_stack_tops.get(pin, []),
                )

        last_top_x = 0
        for i, pin in enumerate(spaced_top, start=0):
            if pin:
                # memorize position to later put component value here
                last_top_x = ((box_width - top_width) // 100 // 2 + i) * 100
                pin.draw(
                    drawing,
                    pin_length,
                    "down",
                    x=last_top_x - off_x,
                    y=box_height + pin_length,
                    stacks=pin_stack_tops.get(pin, []),
                )

        for i, pin in enumerate(spaced_bottom, start=0):
            if pin:
                x = ((box_width - bottom_width) // 100 // 2 + i) * 100
                pin.draw(
                    drawing,
                    pin_length,
                    "up",
                    x=x - off_x,
                    y=-pin_length,
                    stacks=pin_stack_tops.get(pin, []),
                )

        for i, pin in enumerate(self.pins_of_type("nc", unit=unit)):
            # x=0 because of https://klc.kicad.org/symbol/s4/s4.6/
            pin.draw(drawing, pin_length, "right", x=0, y=i * 100, visible=False)

        # Center the symbol
        cx, cy = (
            -math.floor(box_width / 2 / 50) * 50,
            -math.floor(box_height / 2 / 100) * 100 - off_y,
        )
        drawing.translate(Point(cx, cy))

        prop = symbol.get_property("Reference")
        prop.set_pos_mil(cx + box_width / 2, cy + box_height / 2 + 100, 0)
        prop.effects.h_justify = "center"

        prop = symbol.get_property("Value")
        prop.set_pos_mil(cx + box_width / 2, cy + box_height / 2, 0)
        prop.effects.h_justify = "center"

        prop = symbol.get_property("Footprint")
        prop.set_pos_mil(cx + box_width / 2, cy + box_height / 2 - 100, 0)
        prop.effects.h_justify = "center"
        prop.effects.is_hidden = True

        drawing.appendToSymbol(symbol)

    @contextmanager
    def unit(self, unit_name=None):
        self.num_units += 1
        self.unit_names[self.num_units] = unit_name
        yield self.num_units

    def all_pins(self):
        for pin_or_group in chain(
            self.pins, self.pins_left, self.pins_right, self.pins_top, self.pins_bottom
        ):
            if isinstance(pin_or_group, ChipPin):
                yield pin_or_group
            else:
                yield from pin_or_group

    def stack_pins_by_name(self, pin_type):
        sorted_pins = sorted(self.pins_of_type(pin_type), key=lambda pin: pin.name)
        for key, group in groupby(sorted_pins, key=lambda pin: pin.name):
            self.pin_stacks.append(list(group))

    def add_groups_balanced(self, groups, unit=None):
        groups = list(groups)

        for i in range(len(groups) + 1, 0, -1):
            new_len_left = len(
                list(spaced_pins(list(filter_unit(unit, self.pins_left)) + groups[i:]))
            )
            new_len_right = len(
                list(spaced_pins(list(filter_unit(unit, self.pins_right)) + groups[:i]))
            )
            if new_len_left > new_len_right:
                self.pins_left.extend(groups[min(len(groups), i + 1) :])
                self.pins_right.extend(groups[: min(len(groups), i + 1)])
                return

    def assign_pins(self, left=[], right=[], top=[], bottom=[], unit=None):
        assign_unit(unit, chain(left, right, top, bottom))

        self.pins_left.extend(left)
        self.pins_right.extend(right)
        self.pins_top.extend(top)
        self.pins_bottom.extend(bottom)

    def assign_pins_by_type(self, left=[], right=[], top=[], bottom=[], unit=None):
        pins = defaultdict(lambda: [])
        for pin_or_group in self.pins:
            if isinstance(pin_or_group, ChipPin):
                pin_or_group = [pin_or_group]
            for pin in pin_or_group:
                if unit is None or pin.unit is None or pin.unit == unit:
                    pins[pin.graphical_type].append(pin)

        pins = defaultdict(
            lambda: [], {k: sorted(v, key=pinkey) for k, v in pins.items()}
        )

        if unit is not None:
            for graphical_type in chain(left, right, top, bottom):
                for pin in pins[graphical_type]:
                    pin.unit = unit

        for graphical_type in left:
            self.pins_left.append(pins[graphical_type])
            del pins[graphical_type]

        for graphical_type in right:
            self.pins_right.append(pins[graphical_type])
            del pins[graphical_type]

        for graphical_type in top:
            self.pins_top.append(pins[graphical_type])
            del pins[graphical_type]

        for graphical_type in bottom:
            self.pins_bottom.append(pins[graphical_type])
            del pins[graphical_type]

        # Put remaining pins back into self.pins
        self.pins = [pin for pins_of_type in pins.values() for pin in pins_of_type]

    def pins_of_type(
        self, graphical_type, name_regex=".*", only_unassigned=True, unit=None
    ):
        if only_unassigned:
            pin_iter = self.pins
        else:
            pin_iter = chain(
                self.pins,
                self.pins_left,
                self.pins_right,
                self.pins_top,
                self.pins_bottom,
            )

        for pin in pin_iter:
            if pin.graphical_type == graphical_type:
                if unit is None or pin.unit is None or pin.unit == unit:
                    if re.fullmatch(name_regex, pin.name or ""):
                        yield pin
