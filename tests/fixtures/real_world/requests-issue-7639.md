# Requests issue 7639: exception assertion refactor

Source: https://github.com/psf/requests/issues/7639

The report describes tests whose only assertion runs inside an exception
handler. If the expected exception is not raised, the test can pass without
checking the behavior. The proposed correction uses an explicit
`pytest.raises` context and retains the message assertion.

The reduced fixture models that correction. Test Integrity Guard suppresses
TIG002 only when the exception type matches and the replacement assertion is
otherwise textually equivalent after substituting the captured exception
variable with `excinfo.value`. A changed or missing replacement assertion
continues to produce TIG002.

The fixture is a compact behavioral reproduction based on the public issue
discussion, not a verbatim copy of the upstream source.
