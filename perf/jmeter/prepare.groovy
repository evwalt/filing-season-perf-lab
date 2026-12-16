import groovy.json.JsonOutput
import java.util.concurrent.atomic.AtomicLong
import org.apache.jmeter.config.Arguments

// Cache shared fixtures and sequence once for this JMeter process.
if (props.get('filing.sequence') == null) {
    synchronized (props) {
        if (props.get('filing.sequence') == null) {
            def rows = new File('perf/filers.csv').readLines().drop(1).collect { line ->
                def (id, year, cents) = line.split(',')
                [id: id, taxYear: year.toInteger(), refundCents: cents.toInteger()]
            }
            props.put('filing.fixtures', rows)
            props.put('filing.sequence', new AtomicLong())
        }
    }
}
def sequence = props.get('filing.sequence').getAndIncrement()
def fixtures = props.get('filing.fixtures')
def row = fixtures[(sequence % fixtures.size()).intValue()]
def slot = sequence % 20
def operation = slot < 7 ? 'submit' : (slot < 11 ? 'return' : 'refund')
def id = operation == 'submit' ? props.getProperty('runId') + '-' + sequence : row.id
vars.put('filingId', operation == 'submit' ? id : '')
vars.put('expectedId', id)
vars.put('year', row.taxYear.toString())
vars.put('cents', row.refundCents.toString())
vars.put('operation', operation)
sampler.setName(operation)
sampler.setArguments(new Arguments())
sampler.setMethod(operation == 'submit' ? 'POST' : 'GET')
sampler.setPostBodyRaw(operation == 'submit')
if (operation == 'submit') {
    sampler.setPath('/returns')
    sampler.addNonEncodedArgument('', JsonOutput.toJson(row + [id: id]), '')
} else {
    sampler.setPath((operation == 'return' ? '/returns/' : '/refunds/') + id)
}
