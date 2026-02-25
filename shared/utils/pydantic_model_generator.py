"""Generate Pydantic models dynamically from JSON schemas."""

from pathlib import Path
import tempfile
import uuid
import threading
import datamodel_code_generator
import json
import os
import logging
from typing import Type, List
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

_CODEGEN_LOCK = threading.Lock()


def generate_pydantic_model(
    schema: dict,
    model_name: str
) -> Type[BaseModel]:
    """
    Generate a Pydantic model from a JSON schema and return the model class.

    This function is thread-safe and handles working directory changes safely.
    """
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_file = Path(tmp_dir) / f"generated_model_{str(uuid.uuid4())}.py"

            with _CODEGEN_LOCK:
                # Always chdir into a stable directory so Path.cwd() inside the generator never fails
                try:
                    original_cwd = os.getcwd()
                except Exception as e:
                    logger.error(f"Original working directory is invalid: {e}")
                    raise

                gen_exc = None
                try:
                    os.chdir(tmp_dir)

                    datamodel_code_generator.generate(
                        json.dumps(schema),
                        input_file_type="jsonschema",
                        output=output_file,
                        class_name=model_name
                    )
                except Exception as e:
                    logger.error(
                        f"datamodel_code_generator.generate failed: {e}",
                        extra={
                            "tmp_dir": tmp_dir,
                            "model_name": model_name,
                            "schema_size": len(json.dumps(schema)),
                        }
                    )
                    gen_exc = e
                finally:
                    # Attempt to restore cwd; never raise from restore to avoid masking generation errors
                    try:
                        os.chdir(original_cwd)
                    except Exception as restore_err:
                        logger.error(f"Failed to restore working directory: {restore_err}")

                if gen_exc is not None:
                    raise gen_exc

            # Must add 'rebuild_code' to ensure returned schema has valid references to any nested models
            rebuild_code = f"\n{model_name}.model_rebuild()"

            try:
                code = output_file.read_text() + rebuild_code
            except Exception as e:
                logger.error(f"Failed to read generated file: {e}")
                raise

        # Create a namespace with required imports
        namespace = {
            'List': List,
            'BaseModel': BaseModel,
            'Field': Field
        }

        # Execute the code in the namespace
        exec(code, namespace)

        # Return the Pydantic model with the expected name
        for item in namespace.values():
            if isinstance(item, type) and issubclass(item, BaseModel) and item.__name__ == model_name:
                return item

        raise ValueError("No Pydantic model found in generated code")

    except Exception as e:
        logger.error(
            f"Pydantic model generation failed: {e}",
            extra={
                "model_name": model_name,
                "exception_type": type(e).__name__,
            }
        )
        raise
