"""Search FOLIO with an LLM.

Needs an OpenAI API key, in OPENAI_API_KEY or ~/.alea/keys/openai. The last search
runs only when an Anthropic key (ANTHROPIC_API_KEY or ~/.alea/keys/anthropic) exists.
"""

import asyncio
import time

from alea_llm_client import AnthropicModel, OpenAIModel

from folio import FOLIO


async def main():
    #  text to label/classify
    example_text = "review and revise license agreement"

    # set at initialization
    g = FOLIO(llm=OpenAIModel())

    print(f"{g.llm.model} results, all branches:")
    for x in await g.parallel_search_by_llm(
        example_text,
    ):
        print(x)

    # search one set of classes
    print(f"\n\n{g.llm.model} results, areas of law:")
    for x in await g.search_by_llm(
        example_text,
        search_set=g.get_areas_of_law(max_depth=1),
    ):
        print(x)

    # override via property
    try:
        g.llm = AnthropicModel()
    except ValueError as e:
        print(f"\n\nSkipping the second provider: {e}")
        return

    # search specific branches
    print(f"\n\n{g.llm.model} results, three branches:")
    for x in await g.parallel_search_by_llm(
        example_text,
        search_sets=[
            g.get_areas_of_law(max_depth=2),
            g.get_document_artifacts(max_depth=2),
            g.get_player_actors(max_depth=3),
        ],
    ):
        print(x)


if __name__ == "__main__":
    t0 = time.time()
    asyncio.run(main())
    print(time.time() - t0)
