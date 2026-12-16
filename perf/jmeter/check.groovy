import groovy.json.JsonSlurper

def operation = vars.get('operation')
def code = operation == 'submit' ? '201' : '200'
if (prev.getResponseCode() != code) {
    AssertionResult.setFailure(true)
    AssertionResult.setFailureMessage('Unexpected HTTP status ' + prev.getResponseCode())
    return
}
try {
    def result = new JsonSlurper().parseText(prev.getResponseDataAsString())
    def cents = vars.get('cents').toInteger()
    def status = ['submit': 'Received', 'return': 'Processed',
                  'refund': cents == 0 ? 'No refund due' : 'Issued'][operation]
    def valid = result.id == vars.get('expectedId') && result.refundCents == cents &&
        result.status == status && (operation == 'refund' || result.taxYear == vars.get('year').toInteger())
    if (!valid) {
        AssertionResult.setFailure(true)
        AssertionResult.setFailureMessage('Response did not match fixture or submission')
    }
} catch (Exception e) {
    AssertionResult.setFailure(true)
    AssertionResult.setFailureMessage('Expected a JSON response')
}
