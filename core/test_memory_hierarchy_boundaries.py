import pytest

from core.memory_hierarchy import MemoryHierarchy, MemoryLevel, MemoryRecord


def test_memory_hierarchy_rejects_boolean_and_integer_subclass_capacity():
    class Capacity(int):
        pass

    with pytest.raises(ValueError, match="invalid_memory_capacity"):
        MemoryHierarchy(True)
    with pytest.raises(ValueError, match="invalid_memory_capacity"):
        MemoryHierarchy(Capacity(4))


def test_memory_hierarchy_rejects_derived_record_and_invalid_field_types():
    class DerivedRecord(MemoryRecord):
        pass

    hierarchy = MemoryHierarchy()
    with pytest.raises(TypeError, match="memory_record_required"):
        hierarchy.put(DerivedRecord("key", "value", MemoryLevel.L0))
    with pytest.raises(ValueError, match="invalid_memory_key"):
        hierarchy.put(MemoryRecord(1, "value", MemoryLevel.L0))
    with pytest.raises(ValueError, match="invalid_memory_value"):
        hierarchy.put(MemoryRecord("key", b"value", MemoryLevel.L0))


def test_memory_hierarchy_rejects_integer_level_aliases_and_invalid_unicode():
    hierarchy = MemoryHierarchy()
    bad_unicode = chr(0xD800)
    with pytest.raises(ValueError, match="invalid_memory_level"):
        hierarchy.put(MemoryRecord("key", "value", 0))
    with pytest.raises(ValueError, match="invalid_memory_record_unicode"):
        hierarchy.put(MemoryRecord(bad_unicode, "value", MemoryLevel.L0))
    assert hierarchy.get(bad_unicode) is None


def test_memory_hierarchy_bounds_utf8_bytes_and_promotes_atomically():
    hierarchy = MemoryHierarchy(max_records=1)
    record = MemoryRecord("key", "value", MemoryLevel.L0)
    hierarchy.put(record)
    assert hierarchy.promote("key", MemoryLevel.L5) == MemoryRecord("key", "value", MemoryLevel.L5)
    with pytest.raises(ValueError, match="invalid_memory_level"):
        hierarchy.promote("key", 5)
    with pytest.raises(ValueError, match="invalid_memory_record_size"):
        hierarchy.put(MemoryRecord("x" * 257, "value", MemoryLevel.L0))
    with pytest.raises(MemoryError, match="memory_capacity_reached"):
        hierarchy.put(MemoryRecord("other", "value", MemoryLevel.L0))
    assert hierarchy.get("key").level is MemoryLevel.L5
