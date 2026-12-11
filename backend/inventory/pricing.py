INPUT_TOKEN_PRICE = 0.0005
OUTPUT_TOKEN_PRICE = 0.0015


def estimated_cost(input_tokens, output_tokens):
    return round((input_tokens / 1000 * INPUT_TOKEN_PRICE) + (output_tokens / 1000 * OUTPUT_TOKEN_PRICE), 6)
