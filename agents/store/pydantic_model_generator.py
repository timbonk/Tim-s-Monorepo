import json
import tempfile
import time
import uuid
from pathlib import Path

import datamodel_code_generator
from pydantic import BaseModel, Field


def generate_pydantic_model(
    schema: dict,
    model_name: str
) -> type[BaseModel]:
    """
    Generate a Pydantic model from a JSON schema and return the model class.
    """
    # Generate the code
    with tempfile.TemporaryDirectory() as tmp_dir:
        output_file = Path(tmp_dir) / f"generated_model_{uuid.uuid4()!s}.py"
        datamodel_code_generator.generate(
            json.dumps(schema),
            input_file_type = "jsonschema",
            output=output_file,
            class_name = model_name
        )

        # Must add 'rebuild_code' to ensure returned schema has valid references any nested models defined within this code
        rebuild_code = f"\n{model_name}.model_rebuild()"
        code =  output_file.read_text() + rebuild_code

    # Create a namespace with required imports
    namespace = {
        'List': list,
        'BaseModel': BaseModel,
        'Field': Field
    }

    # Execute the code in the namespace
    exec(code, namespace)

    # Return the first Pydantic model found
    for item in namespace.values():
        if isinstance(item, type) and issubclass(item, BaseModel) and item.__name__ == model_name:
            return item

    raise ValueError("No Pydantic model found in generated code")

# Example usage:
if __name__ == "__main__":
    schema = {
        "title": "AssessmentResponse",
        "type": "object",
        "properties": {
            "rating": {
                "title": "Rating",
                "description": "Food quality rating from 1 (perfect) to 5 (completely spoiled)",
                "type": "integer"
            },
            "reason_chain": {
                "title": "Reason Chain",
                "description": "Detailed steps in the reasoning process",
                "type": "array",
                "items": {"type": "string"}
            }
        },
        "required": ["rating", "reason_chain"]
    }

    start_time = time.time()
    # Generate the model
    AssessmentResponse = generate_pydantic_model(schema, "AssessmentResponse")
    # print(f"Model: {AssessmentResponse}")
    end_time = time.time()
    execution_time_ms = (end_time - start_time) * 1000
    print(f"\nModel generation time: {execution_time_ms:.2f} milliseconds")

    # Use the generated model
    assessment = AssessmentResponse(
        rating=2,
        reason_chain=["Step 1: Observed color", "Step 2: Checked texture"]
    )
    print(assessment.model_dump())

    # Validate the model
    try:
        invalid = AssessmentResponse(
            rating="invalid",  # This should fail validation
            reason_chain=[]
        )
    except Exception as e:
        print(f"Validation error (expected): {e}")
