"""
Tests for utils/pydantic_model_generator.py
"""

import threading

from pydantic import BaseModel


from shared.utils.pydantic_model_generator import generate_pydantic_model


class TestGeneratePydanticModel:
    def test_simple_schema(self):
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"},
            },
            "required": ["name"],
        }

        Model = generate_pydantic_model(schema, "Person")

        assert issubclass(Model, BaseModel)
        assert Model.__name__ == "Person"

        instance = Model(name="Alice", age=30)
        assert instance.name == "Alice"
        assert instance.age == 30

    def test_nested_schema(self):
        schema = {
            "type": "object",
            "properties": {
                "user": {
                    "type": "object",
                    "properties": {
                        "email": {"type": "string"},
                    },
                },
            },
        }

        Model = generate_pydantic_model(schema, "Wrapper")

        assert issubclass(Model, BaseModel)
        instance = Model(user={"email": "test@example.com"})
        assert instance.user.email == "test@example.com"

    def test_array_schema(self):
        schema = {
            "type": "object",
            "properties": {
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        }

        Model = generate_pydantic_model(schema, "TaggedItem")

        instance = Model(tags=["a", "b", "c"])
        assert instance.tags == ["a", "b", "c"]

    def test_optional_fields(self):
        schema = {
            "type": "object",
            "properties": {
                "required_field": {"type": "string"},
                "optional_field": {"type": "string"},
            },
            "required": ["required_field"],
        }

        Model = generate_pydantic_model(schema, "OptionalTest")

        instance = Model(required_field="hello")
        assert instance.required_field == "hello"

    def test_different_model_names(self):
        schema = {"type": "object", "properties": {"x": {"type": "integer"}}}

        Model1 = generate_pydantic_model(schema, "ModelA")
        Model2 = generate_pydantic_model(schema, "ModelB")

        assert Model1.__name__ == "ModelA"
        assert Model2.__name__ == "ModelB"

    def test_complex_types(self):
        schema = {
            "type": "object",
            "properties": {
                "count": {"type": "integer"},
                "ratio": {"type": "number"},
                "active": {"type": "boolean"},
            },
        }

        Model = generate_pydantic_model(schema, "ComplexTypes")

        instance = Model(count=42, ratio=3.14, active=True)
        assert instance.count == 42
        assert instance.ratio == 3.14
        assert instance.active is True

    def test_thread_safety(self):
        """Test that concurrent model generation doesn't cause issues."""
        results = []
        errors = []

        def generate_model(name: str):
            try:
                schema = {"type": "object", "properties": {"id": {"type": "integer"}}}
                Model = generate_pydantic_model(schema, name)
                results.append((name, Model.__name__))
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=generate_model, args=(f"Model{i}",))
            for i in range(5)
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == 5
        for name, model_name in results:
            assert name == model_name
