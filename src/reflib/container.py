"Base class for container of references."

import copy
import json
import random
import string

import jsonpatch
import jsonschema

from . import csl_json_schema
from . import utils


class Container:
    "Container of references. The reference id's are converted to lowercase."

    def __init__(self, styling: BaseStyling | None = None):
        self._references = {}  # Key: id (str); value: reference (dict)
        self._original_references = {}  # References before patching.
        self._used = set()  # The ids of references flagged as used.
        self.styling = styling

    def __getitem__(self, id):
        "Return the reference with the given id."
        return self._references[id.casefold()]

    def __contains__(self, id):
        "Is the given id among the references?"
        return id.casefold() in self._references

    def __len__(self):
        "Return the number of references."
        return len(self._references)

    def __iter__(self):
        "Return an iterator over the references, in no particular order."
        return iter(self._references.values())

    def get(self, id, default=None):
        "Return the reference with the given id, or the default."
        return self._references.get(id, default)

    def add(self, reference):
        """Add the reference, which must be in CSL JSON format.

        If there is no `id`, then generate it from the first author family name
        and the issued year, together with a random two-letter suffix.
        Raise ValueError if `id` could not be generated.
        """
        try:
            id = reference["id"].casefold()
        except KeyError:
            try:
                name = utils.safe(reference["author"][0]["family"])
                year = reference["issued"]["date-parts"][0][0]
            except (KeyError, IndexError) as error:
                raise ValueError(f"could not generate id: {str(error)}")
            suffix = random.choice(string.ascii_lowercase) + random.choice(
                string.ascii_lowercase
            )
            id = f"{name}{year}-{suffix}"
            while id in self._references:  # Ensure unique id.
                suffix = random.choice(string.ascii_lowercase) + random.choice(
                    string.ascii_lowercase
                )
                id = f"{name}{year}-{suffix}"
            reference["id"] = id
        if id in self._references:
            raise KeyError(f"reference '{id}' already in references")
        self._references[id] = reference
        self._original_references[id] = copy.deepcopy(reference)

    def references(self):
        "Return a list of the all references, sorted by `styling` (if defined)."
        references = list(self._references.values())
        if self.styling:
            self.styling.sort_references(references)
        return references

    def items(self):
        "Return sequence of tuples (id, reference) for all references."
        return self._references.items()

    def as_dict(self):
        "Return a deep copy of the references dictionary (key: id, value:reference)."
        return copy.deepcopy(self._references)

    def write(self, filepath, indent=None):
        "Write the current references to a CSL JSON format file."
        with open(filepath, "w") as outfile:
            outfile.write(utils.json_indent(list(self), indent=indent))

    def validate(self):
        """Validate the current references against in CSL JSON schema.
        Raises ValueError if any problem.
        """
        for reference in self:
            self.validate_reference(reference)

    def validate_reference(self, reference):
        """Validate the reference against the CSL JSON schema.
        Raises ValueError if any problem.
        """
        try:
            jsonschema.validate(instance=[reference], schema=csl_json_schema.schema)
        except jsonschema.exceptions.ValidationError as error:
            raise ValueError(f"Error in '{reference.get('id')}': {str(error)}")

    def patch(self, patches):
        """Patch the references by applying the given patches in JSON Patch format.
        `patches` is a dictionary with the `id` of a reference as key,
        and the JSON Patch to apply to the reference as a value.
        It is allowed to change the `id` of a reference, as long
        as the new `id` does not conflict with another.
        """
        for id, patch in patches.items():
            try:
                reference = self._references[id]
            except KeyError:
                raise KeyError(f"no such reference '{id}' in references")
            jsonpatch.JsonPatch(patch).apply(reference, in_place=True)
            patched_id = reference["id"].casefold()
            if patched_id != id:
                if patched_id in self:
                    raise KeyError(
                        f"patched reference id '{patched_id}' already in references"
                    )
                self._references[patched_id] = self._references.pop(id)
                self._original_references[patched_id] = self._original_references.pop(
                    id
                )

    def set_used(self, id_or_reference):
        "Flag the reference as used."
        if isinstance(id_or_reference, dict):
            id_or_reference = reference["id"]
        self._used.add(id_or_reference.casefold())

    def is_used(self, reference_or_id):
        "Has the reference been flagged as used?"
        if isinstance(id_or_reference, dict):
            id_or_reference = reference["id"]
        return id_or_reference.casefold() in self._used

    def reset_used(self):
        "Clear the memory of which references have been used."
        self._used.clear()

    @property
    def used_count(self):
        "Number of used references."
        return len(self._used)

    def used_ids(self):
        "Return the set of used reference ids."
        return set(self._used)

    def used_references(self):
        "Return a list of the used references, sorted by `styling` (if defined)."
        references = [self._references[id] for id in self._used]
        if self.styling:
            self.styling.sort_references(references)
        return references

    def set_id(self, reference):
        """Generate and set an identifier for the reference.
        It will be unique within this container.
        """
        assert reference.get("id") is None
        try:
            family = utils.safe(reference["author"][0]["family"])
            year = reference["issued"]["date-parts"][0][0]
            id = family + year
            suffix = iter(string.ascii_lowercase)
            while id in self:
                id = family + year + next(suffix)
        except KeyError, IndexError:  # Desperate solution...
            count = 0
            id = f"id{count}"
            while id in self:
                count += 1
                id = f"id{count}"
        reference["id"] = id
