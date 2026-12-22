# Requests issue 7639: exception assertion refactor

Source: https://github.com/psf/requests/issues/7639

The report describes tests whose only assertion runs inside an exception
handler. If the expected exception is not raised, the test can pass without
checking the behavior. The proposed correction uses an explicit
`pytest.raises` context and retains the message assertion.

The reduced fixture models that correction. The current analyzer reports
TIG002 because it sees the old assertion line disappear, even though the new
assertion preserves the message check and the exception context makes the test
stronger. This is recorded as a known false positive, not as desired behavior.

The fixture is a compact behavioral reproduction based on the public issue
discussion, not a verbatim copy of the upstream source.
