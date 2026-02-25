from typing import Any

from pydantic import BaseModel

from voice.pipeline.tools.get_keypad_input.types import KeypadInput, KeypadInputStatus
from voice.pipeline.tools.get_keypad_input.utils import is_string_field


class GetKeypadInputManager:
    def __init__(
        self,
        store: Any,
        variable_store_schema: type[BaseModel]
    ):
        self.keypad_inputs: list[KeypadInput] = []
        self.store = store
        self.variable_store_schema = variable_store_schema

    def _complete_uncompleted(
        self
    ) -> None:
        """If some of the keypad inputs are in progress, complete them"""
        # Using list indexing to modify elements in-place
        for i in range(len(self.keypad_inputs)):
            if self.keypad_inputs[i].status == KeypadInputStatus.IN_PROGRESS:
                self.keypad_inputs[i].status = KeypadInputStatus.COMPLETED

    def get_keypad_input(
        self,
        variable_name: str
    ) -> str:
        # Check if variable exists in schema
        if variable_name not in self.variable_store_schema.model_fields:
            print(f"Incorrect variable name because it does not exist in schema: {variable_name} but {self.variable_store_schema.model_fields}")
            return f"Incorrect variable name {variable_name}"

        # annotation refers to the type hint of the field in the Pydantic model
        # For example, if the model has:
        #     phone_number: str
        # Then annotation for 'phone_number' would be str
        if not is_string_field(self.variable_store_schema.model_fields[variable_name].annotation):
            print(f"Incorrect variable name because it is not a string: {variable_name} but {self.variable_store_schema.model_fields[variable_name].annotation}")
            return f"Incorrect variable name {variable_name}"

        #its a valid variable
        self._complete_uncompleted()

        #if the variable is already in the list, clear it
        if any(input.name == variable_name for input in self.keypad_inputs):
            keypad_input = next(input for input in self.keypad_inputs if input.name == variable_name)
            keypad_input.status = KeypadInputStatus.IN_PROGRESS
            keypad_input.num_digits = 0

            #reset the actual value as well
            setattr(self.store, variable_name, "")
            return f"Successfully reset existing keypad input for {variable_name}"

        #add the variable to the list
        self.keypad_inputs.append(KeypadInput(name=variable_name, num_digits=0, status=KeypadInputStatus.IN_PROGRESS))

        #reset the value in store just in case it exists
        setattr(self.store, variable_name, "")
        return f"Successfully created new keypad input for {variable_name}"

    def handle_dtmf_input(
        self,
        value: str #single digit input from keypad
    ) -> None:
        pending_input = next((input for input in self.keypad_inputs if input.status == KeypadInputStatus.IN_PROGRESS), None)

        if pending_input is None:
            print(f"No pending input found for {value}, skipping...")
            return

        if value == "#":
            pending_input.status = KeypadInputStatus.COMPLETED
            return

        #update the value in store otherwise
        current_value = getattr(self.store, pending_input.name)
        current_value += value
        setattr(self.store, pending_input.name, current_value)

        #update the number of digits
        pending_input.num_digits += 1
        return

    @property
    def status(
        self
    ) -> str | None:
        """Get a string of all the keypad inputs and their statuses"""
        if len(self.keypad_inputs) == 0:
            return None

        final_string = ""
        for input in self.keypad_inputs:
            final_string += f"{input.name}: {input.status.value}, characters: {input.num_digits}\n"

        return final_string
