import pytest

import pyg4ometry.geant4 as _g4
import pyg4ometry.fluka as _fluka
from pyg4ometry.convert import geant42Fluka as _g42f
from pyg4ometry.exceptions import IdenticalNameError
from pyg4ometry.fluka.material import BuiltIn, Material, Compound


def _convert(g4material, materials=True, elements=True, freg=None):
    """Convert a single Geant4 material and return (fluka material, fluka registry)."""
    freg = freg if freg is not None else _fluka.FlukaRegistry()
    return _g42f.geant4Material2Fluka(g4material, freg, materials, elements), freg


def _componentNames(compound):
    return [m.name for m, _ in compound.fractions]


def _waterFromUserElements(byAtoms=True):
    h = _g4.ElementSimple("Hyd", "H", 1, 1.008)
    o = _g4.ElementSimple("Oxy", "O", 8, 16.0)
    water = _g4.MaterialCompound("myWater", 1.0, 2)
    if byAtoms:
        water.add_element_natoms(h, 2)
        water.add_element_natoms(o, 1)
    else:
        water.add_element_massfraction(h, 0.112)
        water.add_element_massfraction(o, 0.888)
    return water


# NIST materials and FLUKA built-ins.


@pytest.mark.parametrize(
    ("g4name", "flukaName"),
    [
        ("G4_WATER", "WATER"),
        ("G4_AIR", "AIR"),
        ("G4_Fe", "IRON"),
        ("G4_Galactic", "VACUUM"),
    ],
)
def test_nistSubstitutedByBuiltIn(g4name, flukaName):
    fm, freg = _convert(_g4.MaterialPredefined(g4name))
    assert isinstance(fm, BuiltIn)
    assert fm.name == flukaName
    assert freg.materialLong2ShortName[g4name] == flukaName


def test_nistCompoundFullExpansion():
    fm, _ = _convert(
        _g4.MaterialPredefined("G4_WATER"), materials=False, elements=False
    )
    assert isinstance(fm, Compound)
    assert fm.density == pytest.approx(1.0)
    assert fm.fractionType == "mass"
    assert _componentNames(fm) == ["G4_H", "G4_O"]
    assert sum(f for _, f in fm.fractions) == pytest.approx(1.0, rel=1e-5)
    # Each NIST element is expanded into its natural isotopes.
    hydrogen = fm.fractions[0][0]
    assert isinstance(hydrogen, Compound)
    assert hydrogen.fractionType == "atomic"
    assert [m.massNumber for m, _ in hydrogen.fractions] == [1, 2]


def test_nistCompoundWithBuiltInElements():
    fm, _ = _convert(_g4.MaterialPredefined("G4_WATER"), materials=False, elements=True)
    assert isinstance(fm, Compound)
    assert _componentNames(fm) == ["HYDROGEN", "OXYGEN"]
    assert all(isinstance(m, BuiltIn) for m, _ in fm.fractions)


def test_nistElementAsMaterialFullExpansion():
    fm, _ = _convert(_g4.MaterialPredefined("G4_Li"), materials=False, elements=False)
    assert isinstance(fm, Compound)
    assert fm.name == "G4_Li"
    assert fm.density == pytest.approx(0.534)
    assert fm.fractionType == "atomic"
    isotopes = [m for m, _ in fm.fractions]
    assert [i.massNumber for i in isotopes] == [6, 7]
    assert all(i.atomicNumber == 3 for i in isotopes)
    assert [f for _, f in fm.fractions] == pytest.approx([0.0759, 0.9241])


def test_nistElementWithoutBuiltInEquivalent():
    # G4_Li has no FLUKA built-in, so it is expanded even with built-ins enabled.
    fm, _ = _convert(_g4.MaterialPredefined("G4_Li"))
    assert isinstance(fm, Compound)
    assert fm.name == "G4_Li"


@pytest.mark.xfail(
    strict=True,
    reason="Converted BuiltIn has no density, so density-matched aliasing never happens.",
)
def test_nistObjectFromTableMatchesPredefined():
    # nist_material_2geant4Material gives a "composite" rather than "nist" material.
    fm, _ = _convert(_g4.nist_material_2geant4Material("G4_Fe"))
    assert isinstance(fm, BuiltIn)
    assert fm.name == "IRON"


# Pressure of gases.


def _matProp(fm):
    cards = [c for c in fm.toCards() if c.keyword == "MAT-PROP"]
    return cards[0] if cards else None


def test_nistGasPressure():
    fm, _ = _convert(_g4.MaterialPredefined("G4_AIR"), materials=False, elements=False)
    assert fm.pressure == pytest.approx(1.0)  # NIST gases are at 1 atm.
    assert _matProp(fm).what1 == pytest.approx(1.0)
    assert _matProp(fm).what4 == fm.name


def test_nistElementGasPressure():
    fm, _ = _convert(_g4.MaterialPredefined("G4_Ar"), materials=False, elements=False)
    assert fm.pressure == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("value", "unit", "atm"),
    [
        (0.5 * 101325, "pascal", 0.5),
        (2.0, "bar", 2.0e5 / 101325),
        (3.0, "atmosphere", 3.0),
    ],
)
def test_customGasPressure(value, unit, atm):
    gas = _g4.MaterialCompound("myGas", 0.002, 1, state="gas")
    gas.add_element_massfraction(_g4.ElementSimple("Nit", "N", 7, 14.007), 1.0)
    gas.set_pressure(value, unit)
    fm, _ = _convert(gas)
    assert isinstance(fm, Compound)
    assert fm.pressure == pytest.approx(atm)
    assert _matProp(fm).what1 == pytest.approx(atm)


def test_gasWithoutPressure():
    gas = _g4.MaterialCompound("myGas", 0.002, 1, state="gas")
    gas.add_element_massfraction(_g4.ElementSimple("Nit", "N", 7, 14.007), 1.0)
    fm, _ = _convert(gas)
    assert fm.pressure is None
    assert _matProp(fm) is None


def test_solidHasNoPressure():
    fm, _ = _convert(_g4.MaterialPredefined("G4_WATER"), materials=False)
    assert fm.pressure is None


@pytest.mark.xfail(
    strict=True, reason="Pressure is not converted for 'simple' materials."
)
def test_simpleGasPressure():
    gas = _g4.MaterialSingleElement(
        "myHe", 2, 4.0026, 0.0002, state="gas", pressure=2 * 101325
    )
    fm, _ = _convert(gas)
    assert fm.pressure == pytest.approx(2.0)


# User-defined materials, elements and isotopes.


def test_simpleMaterial():
    fm, freg = _convert(_g4.MaterialSingleElement("myIron", 26, 55.85, 7.0))
    assert isinstance(fm, Material)
    assert fm.atomicNumber == 26
    assert fm.density == pytest.approx(7.0)
    assert fm.longName == "myIron"
    assert freg.materialLong2ShortName["myIron"] == fm.name


@pytest.mark.xfail(
    strict=True, reason="The user atomic weight of a 'simple' material is dropped."
)
def test_simpleMaterialAtomicMass():
    fm, _ = _convert(_g4.MaterialSingleElement("myIron", 26, 55.85, 7.0))
    assert fm.atomicMass == pytest.approx(55.85)


def test_compositeByAtoms():
    fm, _ = _convert(_waterFromUserElements(byAtoms=True), elements=False)
    assert isinstance(fm, Compound)
    assert fm.density == pytest.approx(1.0)
    assert fm.fractionType == "atomic"
    assert [f for _, f in fm.fractions] == [2.0, 1.0]
    assert [m.atomicNumber for m, _ in fm.fractions] == [1, 8]


def test_compositeByMass():
    fm, _ = _convert(_waterFromUserElements(byAtoms=False), elements=False)
    assert fm.fractionType == "mass"
    assert [f for _, f in fm.fractions] == pytest.approx([0.112, 0.888])
    # Mass fractions are written as negative numbers on the COMPOUND card.
    compoundCard = next(c for c in fm.toCards() if c.keyword == "COMPOUND")
    assert compoundCard.what1 == pytest.approx(-0.112)


@pytest.mark.xfail(
    strict=True,
    reason="element-simple passes atomic mass into the massNumber argument.",
)
def test_userElementAtomicMassKeptWithoutBuiltIns():
    fm, _ = _convert(_waterFromUserElements(), elements=False)
    assert [m.atomicMass for m, _ in fm.fractions] == pytest.approx([1.008, 16.0])


def test_userElementNamesAreSequential():
    fm, _ = _convert(_waterFromUserElements(), elements=False)
    assert _componentNames(fm) == ["ME0000", "ME0001"]
    assert fm.name == "M0000000"


def test_mixtureOfMaterials():
    water = _g4.MaterialPredefined("G4_WATER")
    myWater = _waterFromUserElements()
    mix = _g4.MaterialCompound("mix", 1.0, 2)
    mix.add_material(water, 0.3)
    mix.add_material(myWater, 0.7)
    fm, _ = _convert(mix)
    assert fm.fractionType == "mass"
    assert fm.fractions[0][0].name == "WATER"
    assert isinstance(fm.fractions[1][0], Compound)
    assert fm.fractions[1][0].longName == "myWater"


def _userIsotopeElement(name, isotopes):
    el = _g4.ElementIsotopeMixture(name, "U", len(isotopes))
    for iso, abundance in isotopes:
        el.add_isotope(iso, abundance)
    return el


def test_userIsotopeElement():
    u235 = _g4.Isotope("U235", 92, 235, 235.044)
    u238 = _g4.Isotope("U238", 92, 238, 238.051)
    enriched = _userIsotopeElement("enrichedU", [(u235, 0.2), (u238, 0.8)])
    fuel = _g4.MaterialCompound("fuel", 19.0, 1)
    fuel.add_element_massfraction(enriched, 1.0)
    fm, _ = _convert(fuel)
    # Density differs from natural uranium, so a compound is made rather than an alias.
    assert fm.longName == "fuel"
    assert fm.density == pytest.approx(19.0)
    element = fm.fractions[0][0]
    assert element.fractionType == "atomic"
    assert [m.massNumber for m, _ in element.fractions] == [235, 238]
    assert [f for _, f in element.fractions] == [0.2, 0.8]
    assert _componentNames(element) == ["MI000", "MI001"]


@pytest.mark.xfail(
    strict=True,
    raises=IndexError,
    reason="Re-used isotopes have their comment cleared.",
)
def test_isotopesSharedBetweenElements():
    u235 = _g4.Isotope("U235", 92, 235, 235.044)
    u238 = _g4.Isotope("U238", 92, 238, 238.051)
    low = _userIsotopeElement("lowU", [(u235, 0.05), (u238, 0.95)])
    high = _userIsotopeElement("highU", [(u235, 0.9), (u238, 0.1)])
    mix = _g4.MaterialCompound("mixU", 19.0, 2)
    mix.add_element_massfraction(low, 0.5)
    mix.add_element_massfraction(high, 0.5)
    _convert(mix)


# Reuse, caching and aliasing.


def test_materialConvertedOnce():
    water = _waterFromUserElements()
    fm1, freg = _convert(water)
    n = len(freg.materials)
    fm2, _ = _convert(water, freg=freg)
    assert fm1 is fm2
    assert len(freg.materials) == n


def test_elementDensityIsNaturalDensity():
    # Elements are defined once and shared, so they carry the natural density
    # regardless of the density of the compound that first uses them.
    li = _g4.nist_element_2geant4Element("G4_Li")
    light = _g4.MaterialCompound("light", 0.1, 2)
    light.add_element_massfraction(li, 0.5)
    light.add_element_massfraction(_g4.nist_element_2geant4Element("G4_Be"), 0.5)
    fm, freg = _convert(light, elements=False)
    assert fm.fractions[0][0].density == pytest.approx(0.534)
    direct, _ = _convert(_g4.MaterialPredefined("G4_Li"), elements=False, freg=freg)
    assert direct is fm.fractions[0][0]
    assert direct.density == pytest.approx(0.534)


@pytest.mark.xfail(
    strict=True,
    reason="Converted BuiltIn has no density, so density-matched aliasing never happens.",
)
def test_singleComponentSameDensityIsAliased():
    iron = _g4.MaterialCompound("myIron", 7.874, 1)
    iron.add_element_massfraction(_g4.nist_element_2geant4Element("G4_Fe"), 1.0)
    fm, freg = _convert(iron)
    assert fm.name == "IRON"
    assert freg.materialLong2ShortName["myIron"] == "IRON"


def test_singleComponentDifferentDensityIsCompound():
    iron = _g4.MaterialCompound("lightIron", 3.0, 1)
    iron.add_element_massfraction(_g4.nist_element_2geant4Element("G4_Fe"), 1.0)
    fm, freg = _convert(iron)
    assert isinstance(fm, Compound)
    assert fm.density == pytest.approx(3.0)
    assert _componentNames(fm) == ["IRON"]
    assert freg.materialLong2ShortName["lightIron"] == fm.name


def test_singleComponentDifferentDensityOfMaterial():
    air = _g4.nist_material_2geant4Material("G4_AIR")
    denseAir = _g4.MaterialCompound(
        "denseAir", air.density * 12, 1, state="gas", pressure=12 * 101325
    )
    denseAir.add_material(air, 1.0)
    fm, _ = _convert(denseAir)
    assert isinstance(fm, Compound)
    assert fm.density == pytest.approx(0.00120479 * 12)
    assert fm.pressure == pytest.approx(12.0)


def test_singleComponentSameDensityDifferentPressure():
    air = _g4.nist_material_2geant4Material("G4_AIR")
    otherAir = _g4.MaterialCompound(
        "otherAir", 0.00120479, 1, state="gas", pressure=2 * 101325
    )
    otherAir.add_material(air, 1.0)
    fm, _ = _convert(otherAir)
    assert fm.pressure == pytest.approx(2.0)


def test_aliasCollisionRaises():
    freg = _fluka.FlukaRegistry()
    m = Material("MAT1", 26, 7.0, flukaregistry=freg, longName="a")
    with pytest.raises(IdenticalNameError):
        freg.addMaterialAlias(m, "a")


# Errors and limits.


def test_arbitraryMaterialRaises():
    with pytest.raises(ValueError, match="arbitrary type"):
        _convert(_g4.MaterialArbitrary("whatever"))


def test_tooManyComponentsRaises():
    mat = _g4.MaterialCompound("many", 1.0, 81)
    for i in range(81):
        mat.add_element_massfraction(
            _g4.ElementSimple(f"el{i}", "H", 1, 1.008), 1.0 / 81
        )
    with pytest.raises(ValueError, match="80 components"):
        _convert(mat)


def test_eightyComponentsAccepted():
    mat = _g4.MaterialCompound("many", 1.0, 80)
    for i in range(80):
        mat.add_element_massfraction(
            _g4.ElementSimple(f"el{i}", "H", 1, 1.008), 1.0 / 80
        )
    fm, _ = _convert(mat, elements=False)
    assert len(fm.fractions) == 80


def test_flukaNameTooLongRaises():
    with pytest.raises(ValueError, match="longer than 8"):
        Material("NINECHARS", 26, 7.0)


@pytest.mark.parametrize(
    ("method", "counter", "last", "limit"),
    [
        ("_getNextMaterialName", "_iMaterial", "M9999999", 9999999),
        ("_getNextElementName", "_iElement", "ME9999", 9999),
        ("_getNextIsotopeName", "_iIsotope", "MI999", 999),
    ],
)
def test_nameCounterLimits(method, counter, last, limit):
    freg = _fluka.FlukaRegistry()
    setattr(freg, counter, limit)
    assert getattr(freg, method)() == last
    with pytest.raises(ValueError, match="naming convention"):
        getattr(freg, method)()


@pytest.mark.parametrize(
    "g4name",
    ["G4_AIR", "G4_WATER", "G4_STAINLESS-STEEL", "G4_CONCRETE", "G4_Fe", "G4_U"],
)
def test_allNamesFitFluka(g4name):
    _, freg = _convert(_g4.MaterialPredefined(g4name), materials=False, elements=False)
    assert all(len(name) <= 8 for name in freg.materials)


# Whole registry conversion and output.


def test_geant4Reg2FlukaRegAssignments(tmp_path):
    reg = _g4.Registry()
    ws = _g4.solid.Box("ws", 1000, 1000, 1000, reg)
    bs = _g4.solid.Box("bs", 100, 100, 100, reg)
    wl = _g4.LogicalVolume(ws, _g4.MaterialPredefined("G4_Galactic"), "wl", reg)
    bl = _g4.LogicalVolume(bs, _waterFromUserElements(), "bl", reg)
    _g4.PhysicalVolume([0, 0, 0], [0, 0, 0], bl, "bp", wl, reg)
    reg.setWorld(wl.name)

    freg = _g42f.geant4Reg2FlukaReg(reg)
    shortName = freg.materialLong2ShortName["myWater"]
    assert {v[0] for v in freg.assignmas.values()} == {"BLCKHOLE", "VACUUM", shortName}

    w = _fluka.Writer()
    w.addDetector(freg)
    w.write(tmp_path / "out.inp")
    text = (tmp_path / "out.inp").read_text()
    assert f"ASSIGNMA {shortName}" in text
    assert "* material-composite: myWater" in text
    # Built-in materials must not be redefined in the output.
    assert "MATERIAL, , , , , , , VACUUM" not in text.replace("  ", " ")


def test_commentPrecedesCards():
    m = Material("MAT1", 26, 7.0, comment="hello")
    assert m.flukaFreeString().startswith("* hello\nMATERIAL")


# Geant4 NIST table loading.


def test_nistTableStateVariables():
    air = _g4.nist_materials_name_lookup("G4_AIR")
    assert air["state"] == "gas"
    assert air["pressure"] == pytest.approx(101325)
    assert air["temperature"] == pytest.approx(293.15)
    assert _g4.nist_materials_name_lookup("G4_He")["pressure"] == pytest.approx(101325)


def test_isNistElement():
    assert _g4.is_nist_element("G4_Fe")
    assert not _g4.is_nist_element("G4_WATER")


def test_predefinedStateVariablesLockedAfterConstruction():
    air = _g4.MaterialPredefined("G4_AIR")
    with pytest.raises(ValueError, match="Cannot set pressure"):
        air.set_pressure(1.0)
    with pytest.raises(ValueError, match="Cannot set temperature"):
        air.set_temperature(300)
